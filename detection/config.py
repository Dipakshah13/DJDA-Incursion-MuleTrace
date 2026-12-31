"""Central configuration and thresholds for MuleTrace detection engine."""

from pathlib import Path

# Reproducibility
RANDOM_SEED = 42

# Paths
DETECTION_DIR = Path(__file__).resolve().parent
ARTIFACTS_DIR = DETECTION_DIR / "artifacts"

# Data contract schemas (required columns per CSV)
REQUIRED_COLUMNS = {
    "accounts": ["account_id", "holder_type", "opened_at", "opening_balance"],
    "devices": ["device_id", "device_type"],
    "account_devices": ["account_id", "device_id", "first_seen"],
    "beneficiaries": ["beneficiary_id", "account_id"],
    "transactions": [
        "txn_id",
        "sender_id",
        "receiver_id",
        "amount",
        "timestamp",
        "channel",
        "device_id",
        "beneficiary_id",
    ],
    "complaints": ["complaint_id", "victim_account", "txn_id", "reported_at"],
    "labels": ["account_id", "is_mule", "ring_id", "role"],
}

VALID_HOLDER_TYPES = frozenset({"individual", "merchant", "payroll", "external"})

# Rule thresholds (Step 2)
PASS_THROUGH_MIN_INFLOW_24H = 10_000
PASS_THROUGH_WINDOW_MINUTES = 10
PASS_THROUGH_LOOKBACK_HOURS = 24
PASS_THROUGH_MIN_RATIO = 0.80

FAN_OUT_MIN_RECEIVERS = 3
FAN_OUT_WINDOW_MINUTES = 10

FAN_IN_MIN_SENDERS = 3
FAN_IN_WINDOW_MINUTES = 10

SHARED_DEVICE_MIN_ACCOUNTS = 3

SHIFT_RECENT_HOURS = 24
SHIFT_MIN_PAST_TXNS = 5
SHIFT_JSD_THRESHOLD = 0.5
SHIFT_AMOUNT_BINS = [0, 1_000, 5_000, 20_000, 50_000, float("inf")]

# Scoring & alerting
REVIEW_RISK_THRESHOLD = 30
ALERT_RISK_THRESHOLD = 50
FALLBACK_RULE_WEIGHT = 0.6
FALLBACK_ANOMALY_WEIGHT = 0.4

# Time splits (days from dataset start)
TRAIN_END_DAY = 20
CALIBRATE_END_DAY = 24
TEST_END_DAY = 30
