"""Tests for detection.scoring (Step 7: risk and confidence)."""

from detection.rules import RuleHit
from detection.scoring import score_accounts


def test_calibrated_probability_scoring_and_high_agreement_confidence():
    hits = {
        "ACC1": [
            RuleHit("ACC1", "PASS_THROUGH", "msg"),
            RuleHit("ACC1", "FAN_OUT", "msg"),
            RuleHit("ACC1", "SHARED_DEVICE", "msg"),
            RuleHit("ACC1", "SHIFT", "msg"),
        ]
    }
    res = score_accounts(
        account_ids=["ACC1"],
        rule_hits=hits,
        outlier_scores={"ACC1": 0.85},
        probabilities={"ACC1": 0.88},
        completeness_map={"ACC1": 1.0},
    )
    s = res["ACC1"]
    assert s.risk == 88
    assert s.provisional is False
    # rules_share=0.8, outlier=0.85, prob=0.88 -> very low pstd -> high confidence
    assert s.confidence > 0.9


def test_fallback_scoring_marked_provisional_when_no_model():
    hits = {"ACC1": [RuleHit("ACC1", "PASS_THROUGH", "msg")]}  # rules_share = 0.2
    res = score_accounts(
        account_ids=["ACC1"],
        rule_hits=hits,
        outlier_scores={"ACC1": 0.5},
        probabilities=None,
        completeness_map={"ACC1": 1.0},
    )
    s = res["ACC1"]
    # 100 * (0.6 * 0.2 + 0.4 * 0.5) = 100 * (0.12 + 0.20) = 32
    assert s.risk == 32
    assert s.provisional is True
    assert 0.0 <= s.confidence <= 1.0


def test_disagreeing_signals_lower_confidence():
    res = score_accounts(
        account_ids=["ACC1"],
        rule_hits={},  # rules_share = 0.0
        outlier_scores={"ACC1": 0.0},
        probabilities={"ACC1": 0.9},
        completeness_map={"ACC1": 1.0},
    )
    assert res["ACC1"].confidence < 0.25
