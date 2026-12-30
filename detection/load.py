"""Load and validate MuleTrace CSV files into a dictionary of DataFrames."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Union

import pandas as pd

from detection.config import REQUIRED_COLUMNS, VALID_HOLDER_TYPES

logger = logging.getLogger(__name__)

CORE_TABLES = (
    "accounts",
    "devices",
    "account_devices",
    "beneficiaries",
    "transactions",
    "complaints",
)
OPTIONAL_TABLES = ("labels",)

TIMESTAMP_COLUMNS = {
    "accounts": ["opened_at"],
    "account_devices": ["first_seen"],
    "transactions": ["timestamp"],
    "complaints": ["reported_at"],
}


class DataValidationError(ValueError):
    """Raised when input CSV data violates the MuleTrace data contract."""


def _parse_timestamps(series: pd.Series, table: str, col: str) -> pd.Series:
    """Parse ISO 8601 timestamps and reject any missing or malformed values."""
    if series.isna().any():
        bad_count = int(series.isna().sum())
        raise DataValidationError(
            f"{table}.{col}: {bad_count} missing timestamp(s) found."
        )
    parsed = pd.to_datetime(series, format="ISO8601", errors="coerce")
    bad_mask = parsed.isna()
    if bad_mask.any():
        bad_count = int(bad_mask.sum())
        sample = series[bad_mask].astype(str).head(3).tolist()
        raise DataValidationError(
            f"{table}.{col}: {bad_count} invalid timestamp(s) found (e.g. {sample})."
        )
    return parsed


def _check_required_columns(df: pd.DataFrame, table: str) -> None:
    expected = set(REQUIRED_COLUMNS[table])
    missing = sorted(expected - set(df.columns))
    if missing:
        raise DataValidationError(
            f"{table}.csv is missing required column(s): {missing}"
        )


def validate_frames(frames: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Validate a dictionary of DataFrames against the MuleTrace data contract."""
    for table in CORE_TABLES:
        if table not in frames:
            raise DataValidationError(f"Missing required table '{table}'.")

    validated: dict[str, pd.DataFrame] = {}
    for name, df in frames.items():
        if name in REQUIRED_COLUMNS:
            _check_required_columns(df, name)
        validated[name] = df.copy()

    # 1. Validate accounts
    accounts = validated["accounts"]
    if accounts["account_id"].isna().any():
        raise DataValidationError(
            f"accounts.account_id: {int(accounts['account_id'].isna().sum())} missing value(s)."
        )
    dup_accounts = int(accounts["account_id"].duplicated().sum())
    if dup_accounts > 0:
        raise DataValidationError(
            f"accounts.account_id: {dup_accounts} duplicate account ID(s) found."
        )
    invalid_types = ~accounts["holder_type"].isin(VALID_HOLDER_TYPES)
    if invalid_types.any():
        bad_vals = accounts.loc[invalid_types, "holder_type"].unique().tolist()
        raise DataValidationError(
            f"accounts.holder_type: {int(invalid_types.sum())} invalid holder_type(s): {bad_vals}"
        )
    balances = pd.to_numeric(accounts["opening_balance"], errors="coerce")
    bad_bal = balances.isna() | (balances < 0)
    if bad_bal.any():
        raise DataValidationError(
            f"accounts.opening_balance: {int(bad_bal.sum())} negative or non-numeric balance(s)."
        )
    accounts["opening_balance"] = balances.astype("int64")
    accounts["opened_at"] = _parse_timestamps(accounts["opened_at"], "accounts", "opened_at")

    known_accounts = set(accounts["account_id"].astype(str))

    # 2. Validate devices
    devices = validated["devices"]
    dup_devices = int(devices["device_id"].duplicated().sum())
    if dup_devices > 0:
        raise DataValidationError(
            f"devices.device_id: {dup_devices} duplicate device ID(s) found."
        )

    # 3. Validate account_devices
    acc_dev = validated["account_devices"]
    unknown_ad = ~acc_dev["account_id"].astype(str).isin(known_accounts)
    if unknown_ad.any():
        sample = acc_dev.loc[unknown_ad, "account_id"].head(3).tolist()
        raise DataValidationError(
            f"account_devices.account_id: {int(unknown_ad.sum())} unknown account(s) (e.g. {sample})."
        )
    acc_dev["first_seen"] = _parse_timestamps(
        acc_dev["first_seen"], "account_devices", "first_seen"
    )

    # 4. Validate beneficiaries
    ben = validated["beneficiaries"]
    unknown_ben = ~ben["account_id"].astype(str).isin(known_accounts)
    if unknown_ben.any():
        sample = ben.loc[unknown_ben, "account_id"].head(3).tolist()
        raise DataValidationError(
            f"beneficiaries.account_id: {int(unknown_ben.sum())} unknown account(s) (e.g. {sample})."
        )

    # 5. Validate transactions
    txns = validated["transactions"]
    if txns["txn_id"].isna().any():
        raise DataValidationError(
            f"transactions.txn_id: {int(txns['txn_id'].isna().sum())} missing transaction ID(s)."
        )
    dup_txns = int(txns["txn_id"].duplicated().sum())
    if dup_txns > 0:
        sample = txns.loc[txns["txn_id"].duplicated(), "txn_id"].head(3).tolist()
        raise DataValidationError(
            f"transactions.txn_id: {dup_txns} duplicate transaction ID(s) found (e.g. {sample})."
        )

    amounts = pd.to_numeric(txns["amount"], errors="coerce")
    bad_amounts = amounts.isna() | (amounts <= 0)
    if bad_amounts.any():
        raise DataValidationError(
            f"transactions.amount: {int(bad_amounts.sum())} transaction(s) with amount <= 0 or non-numeric."
        )
    txns["amount"] = amounts.astype("int64")

    unknown_senders = ~txns["sender_id"].astype(str).isin(known_accounts)
    if unknown_senders.any():
        sample = txns.loc[unknown_senders, "sender_id"].head(3).tolist()
        raise DataValidationError(
            f"transactions.sender_id: {int(unknown_senders.sum())} unknown sender account(s) (e.g. {sample})."
        )

    unknown_receivers = ~txns["receiver_id"].astype(str).isin(known_accounts)
    if unknown_receivers.any():
        sample = txns.loc[unknown_receivers, "receiver_id"].head(3).tolist()
        raise DataValidationError(
            f"transactions.receiver_id: {int(unknown_receivers.sum())} unknown receiver account(s) (e.g. {sample})."
        )

    txns["timestamp"] = _parse_timestamps(txns["timestamp"], "transactions", "timestamp")

    # 6. Validate complaints
    complaints = validated["complaints"]
    if not complaints.empty:
        unknown_victims = ~complaints["victim_account"].astype(str).isin(known_accounts)
        if unknown_victims.any():
            raise DataValidationError(
                f"complaints.victim_account: {int(unknown_victims.sum())} unknown account(s)."
            )
        known_txns = set(txns["txn_id"].astype(str))
        unknown_cmp_txn = ~complaints["txn_id"].astype(str).isin(known_txns)
        if unknown_cmp_txn.any():
            raise DataValidationError(
                f"complaints.txn_id: {int(unknown_cmp_txn.sum())} unknown transaction ID(s)."
            )
        complaints["reported_at"] = _parse_timestamps(
            complaints["reported_at"], "complaints", "reported_at"
        )

    # 7. Validate optional labels
    if "labels" in validated:
        labels = validated["labels"]
        unknown_lbl = ~labels["account_id"].astype(str).isin(known_accounts)
        if unknown_lbl.any():
            raise DataValidationError(
                f"labels.account_id: {int(unknown_lbl.sum())} unknown account(s)."
            )

    return validated


def load_data(data_dir: Union[str, Path]) -> dict[str, pd.DataFrame]:
    """Read CSV files from ``data_dir`` into validated DataFrames.

    Reports loaded row counts via logging and raises ``DataValidationError`` on
    any contract violation without silently dropping rows.
    """
    base = Path(data_dir)
    if not base.is_dir():
        raise FileNotFoundError(f"Data directory not found: {base}")

    frames: dict[str, pd.DataFrame] = {}
    for table in CORE_TABLES:
        csv_path = base / f"{table}.csv"
        if not csv_path.is_file():
            raise DataValidationError(f"Missing required CSV file: {csv_path}")
        frames[table] = pd.read_csv(csv_path, dtype=str, keep_default_na=True)

    for table in OPTIONAL_TABLES:
        csv_path = base / f"{table}.csv"
        if csv_path.is_file():
            frames[table] = pd.read_csv(csv_path, dtype=str, keep_default_na=True)

    validated = validate_frames(frames)
    counts = {name: len(df) for name, df in validated.items()}
    logger.info("Loaded and validated tables: %s", counts)
    return validated
