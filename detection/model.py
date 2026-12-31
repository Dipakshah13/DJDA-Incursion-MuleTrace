"""XGBoost classifier, Platt calibration, SHAP explanations, and training CLI."""

from __future__ import annotations

import argparse
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd
import shap
import xgboost as xgb
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, precision_score, recall_score, roc_auc_score

from detection.config import (
    ARTIFACTS_DIR,
    CALIBRATE_END_DAY,
    RANDOM_SEED,
    TEST_END_DAY,
    TRAIN_END_DAY,
)
from detection.features import FEATURE_COLUMNS, build_features
from detection.load import load_data

MODEL_JSON_NAME = "xgb_model.json"
META_JSON_NAME = "model_meta.json"
METRICS_JSON_NAME = "metrics.json"


def _gpu_works() -> bool:
    """Run a tiny GPU test fit to verify CUDA XGBoost works on this machine."""
    try:
        rng = np.random.default_rng(RANDOM_SEED)
        X = rng.normal(size=(64, 4)).astype(np.float32)
        y = (X[:, 0] > 0).astype(np.int32)
        clf = xgb.XGBClassifier(
            n_estimators=4,
            max_depth=3,
            tree_method="hist",
            device="cuda",
            random_state=RANDOM_SEED,
            eval_metric="logloss",
        )
        clf.fit(X, y)
        return True
    except Exception:
        return False


def resolve_device(requested: str) -> str:
    """Resolve 'auto|cpu|cuda' into 'cpu' or 'cuda' safely."""
    req = requested.lower()
    if req == "cpu":
        return "cpu"
    if req == "cuda":
        if not _gpu_works():
            raise RuntimeError("CUDA requested (--device cuda) but GPU test run failed.")
        return "cuda"
    if req == "auto":
        return "cuda" if _gpu_works() else "cpu"
    raise ValueError(f"Invalid --device '{requested}'. Expected auto, cpu, or cuda.")


def _assign_time_splits(
    frames: dict[str, pd.DataFrame],
) -> tuple[
    tuple[pd.Timestamp, pd.Timestamp, pd.Timestamp],
    dict[str, list[str]],
]:
    """Split accounts into disjoint train (1-20d), calibrate (21-24d), test (25-30d).

    Mules are assigned to the split in which their ring's active transactions
    occur; honest accounts are partitioned deterministically across the 3 splits.
    """
    txns = frames["transactions"]
    labels = frames["labels"].set_index("account_id")
    t_max = txns["timestamp"].max()
    t_start = t_max.normalize() - pd.Timedelta(days=TEST_END_DAY - 1)

    train_end = t_start + pd.Timedelta(days=TRAIN_END_DAY - 1, hours=23, minutes=59, seconds=59)
    cal_end = t_start + pd.Timedelta(days=CALIBRATE_END_DAY - 1, hours=23, minutes=59, seconds=59)
    test_end = t_max

    # Determine each ring's peak activity timestamp
    mule_mask = labels["is_mule"].astype(str) == "1"
    mule_ids = labels.index[mule_mask].astype(str).tolist()
    ring_of = labels.loc[mule_ids, "ring_id"].astype(str).to_dict()

    ring_times: dict[str, list[pd.Timestamp]] = {}
    mule_set = set(mule_ids)
    for row in txns.itertuples(index=False):
        for acc in (str(row.sender_id), str(row.receiver_id)):
            if acc in mule_set:
                rid = ring_of[acc]
                # Ignore tiny dormant history before t_start
                if row.timestamp >= t_start:
                    ring_times.setdefault(rid, []).append(row.timestamp)

    ring_split: dict[str, str] = {}
    for rid, ts_list in ring_times.items():
        med_ts = pd.Series(ts_list).median()
        if med_ts <= train_end:
            ring_split[rid] = "train"
        elif med_ts <= cal_end:
            ring_split[rid] = "calibrate"
        else:
            ring_split[rid] = "test"

    splits: dict[str, list[str]] = {"train": [], "calibrate": [], "test": []}
    for aid in mule_ids:
        sp = ring_split.get(ring_of[aid], "train")
        splits[sp].append(aid)

    honest_ids = labels.index[~mule_mask].astype(str).tolist()
    rng = np.random.default_rng(RANDOM_SEED)
    perm = rng.permutation(len(honest_ids))
    n_train = int(0.60 * len(honest_ids))
    n_cal = int(0.20 * len(honest_ids))

    for idx in perm[:n_train]:
        splits["train"].append(honest_ids[idx])
    for idx in perm[n_train : n_train + n_cal]:
        splits["calibrate"].append(honest_ids[idx])
    for idx in perm[n_train + n_cal :]:
        splits["test"].append(honest_ids[idx])

    return (train_end, cal_end, test_end), splits


@dataclass
class MuleModelBundle:
    """Loaded XGBoost model + Platt calibrator + SHAP explainer."""

    booster: xgb.XGBClassifier
    platt_coef: float
    platt_intercept: float
    feature_columns: list[str]
    device: str

    def predict_proba(self, features: pd.DataFrame) -> dict[str, float]:
        """Return calibrated mule probabilities in [0, 1] per account_id."""
        if features.empty:
            return {}
        X = features.reindex(columns=self.feature_columns, fill_value=0.0).to_numpy(dtype=np.float32)
        self.booster.set_params(device="cpu")
        raw_p = np.clip(self.booster.predict_proba(X)[:, 1], 1e-6, 1.0 - 1e-6)
        logits = np.log(raw_p / (1.0 - raw_p))
        z = self.platt_coef * logits + self.platt_intercept
        cal_p = 1.0 / (1.0 + np.exp(-np.clip(z, -30.0, 30.0)))
        return {str(idx): float(p) for idx, p in zip(features.index, cal_p)}

    def explain_top3(self, features: pd.DataFrame) -> dict[str, list[dict[str, Any]]]:
        """Return top 3 SHAP signals per account_id (separate from rule facts)."""
        if features.empty:
            return {}
        X = features.reindex(columns=self.feature_columns, fill_value=0.0).to_numpy(dtype=np.float32)
        explainer = shap.TreeExplainer(self.booster)
        shap_vals = explainer.shap_values(X)
        if isinstance(shap_vals, list):
            shap_vals = shap_vals[1]

        out: dict[str, list[dict[str, Any]]] = {}
        for row_idx, acc_id in enumerate(features.index):
            vals = shap_vals[row_idx]
            top_idx = np.argsort(np.abs(vals))[::-1][:3]
            signals = []
            for j in top_idx:
                impact = float(vals[j])
                fname = self.feature_columns[int(j)]
                fval = float(X[row_idx, int(j)])
                signals.append(
                    {
                        "feature": fname,
                        "impact": round(impact, 4),
                        "direction": "increases_risk" if impact >= 0 else "decreases_risk",
                        "value": round(fval, 4),
                    }
                )
            out[str(acc_id)] = signals
        return out

    def save(self, artifacts_dir: Path | str = ARTIFACTS_DIR) -> None:
        out_dir = Path(artifacts_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        self.booster.save_model(str(out_dir / MODEL_JSON_NAME))
        meta = {
            "platt_coef": self.platt_coef,
            "platt_intercept": self.platt_intercept,
            "feature_columns": self.feature_columns,
            "device": self.device,
            "random_seed": RANDOM_SEED,
        }
        (out_dir / META_JSON_NAME).write_text(json.dumps(meta, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, artifacts_dir: Path | str = ARTIFACTS_DIR) -> Optional["MuleModelBundle"]:
        base = Path(artifacts_dir)
        model_path = base / MODEL_JSON_NAME
        meta_path = base / META_JSON_NAME
        if not model_path.is_file() or not meta_path.is_file():
            return None
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        booster = xgb.XGBClassifier()
        booster.load_model(str(model_path))
        return cls(
            booster=booster,
            platt_coef=float(meta["platt_coef"]),
            platt_intercept=float(meta["platt_intercept"]),
            feature_columns=list(meta["feature_columns"]),
            device=str(meta.get("device", "cpu")),
        )


def _fit_xgb(
    X_train: np.ndarray, y_train: np.ndarray, device: str
) -> tuple[xgb.XGBClassifier, float]:
    pos = int(y_train.sum())
    neg = int(len(y_train) - pos)
    scale_pos = float(neg / max(pos, 1))
    clf = xgb.XGBClassifier(
        n_estimators=120,
        max_depth=4,
        learning_rate=0.08,
        subsample=0.85,
        colsample_bytree=0.85,
        scale_pos_weight=scale_pos,
        tree_method="hist",
        device=device,
        random_state=RANDOM_SEED,
        eval_metric="logloss",
    )
    t0 = time.perf_counter()
    clf.fit(X_train, y_train)
    elapsed = time.perf_counter() - t0
    return clf, elapsed


def train_model(
    data_dir: Path | str = Path("data/generated"),
    artifacts_dir: Path | str = ARTIFACTS_DIR,
    device_arg: str = "auto",
    benchmark_both: bool = True,
) -> dict[str, Any]:
    """Train XGBoost + Platt calibration on time-split data and save artifacts."""
    frames = load_data(data_dir)
    if "labels" not in frames:
        raise ValueError("labels.csv is required for training.")

    (train_end, cal_end, test_end), splits = _assign_time_splits(frames)
    labels = frames["labels"].set_index("account_id")["is_mule"].astype(int)

    # Build features strictly up to each split's end timestamp
    feat_train_all = build_features(frames, as_of=train_end)
    feat_cal_all = build_features(frames, as_of=cal_end)
    feat_test_all = build_features(frames, as_of=test_end)

    X_train = feat_train_all.loc[splits["train"], FEATURE_COLUMNS].to_numpy(dtype=np.float32)
    y_train = labels.loc[splits["train"]].to_numpy(dtype=np.int32)

    X_cal = feat_cal_all.loc[splits["calibrate"], FEATURE_COLUMNS].to_numpy(dtype=np.float32)
    y_cal = labels.loc[splits["calibrate"]].to_numpy(dtype=np.int32)

    X_test = feat_test_all.loc[splits["test"], FEATURE_COLUMNS].to_numpy(dtype=np.float32)
    y_test = labels.loc[splits["test"]].to_numpy(dtype=np.int32)

    chosen_device = resolve_device(device_arg)
    timings_sec: dict[str, Optional[float]] = {"cpu": None, "cuda": None}

    if benchmark_both:
        clf_cpu, t_cpu = _fit_xgb(X_train, y_train, "cpu")
        timings_sec["cpu"] = round(t_cpu, 4)
        if _gpu_works():
            clf_gpu, t_gpu = _fit_xgb(X_train, y_train, "cuda")
            timings_sec["cuda"] = round(t_gpu, 4)
            booster = clf_gpu if chosen_device == "cuda" else clf_cpu
        else:
            booster = clf_cpu
    else:
        booster, t_sel = _fit_xgb(X_train, y_train, chosen_device)
        timings_sec[chosen_device] = round(t_sel, 4)

    # Platt calibration on calibrate split (days 21-24)
    booster.set_params(device="cpu")
    raw_cal = np.clip(booster.predict_proba(X_cal)[:, 1], 1e-6, 1.0 - 1e-6)
    cal_logits = np.log(raw_cal / (1.0 - raw_cal)).reshape(-1, 1)
    lr = LogisticRegression(random_state=RANDOM_SEED)
    lr.fit(cal_logits, y_cal)

    bundle = MuleModelBundle(
        booster=booster,
        platt_coef=float(lr.coef_[0][0]),
        platt_intercept=float(lr.intercept_[0]),
        feature_columns=list(FEATURE_COLUMNS),
        device=chosen_device,
    )
    bundle.save(artifacts_dir)

    # Evaluate on held-out test split (days 25-30)
    test_probs_map = bundle.predict_proba(feat_test_all.loc[splits["test"]])
    y_prob = np.array([test_probs_map[a] for a in splits["test"]], dtype=np.float64)
    y_pred = (y_prob >= 0.5).astype(np.int32)

    metrics = {
        "device_used": chosen_device,
        "timings_sec": timings_sec,
        "split_counts": {
            "train": {"total": len(y_train), "mules": int(y_train.sum())},
            "calibrate": {"total": len(y_cal), "mules": int(y_cal.sum())},
            "test": {"total": len(y_test), "mules": int(y_test.sum())},
        },
        "test_metrics": {
            "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
            "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
            "f1": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
            "roc_auc": round(float(roc_auc_score(y_test, y_prob)), 4),
        },
    }
    out_dir = Path(artifacts_dir)
    (out_dir / METRICS_JSON_NAME).write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Train MuleTrace XGBoost model.")
    parser.add_argument("--data", default="data/generated", help="Dataset directory")
    parser.add_argument("--artifacts", default=str(ARTIFACTS_DIR), help="Artifacts output dir")
    parser.add_argument(
        "--device",
        default="auto",
        choices=["auto", "cpu", "cuda"],
        help="Training device for XGBoost",
    )
    args = parser.parse_args()
    metrics = train_model(
        data_dir=args.data,
        artifacts_dir=args.artifacts,
        device_arg=args.device,
        benchmark_both=True,
    )
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
