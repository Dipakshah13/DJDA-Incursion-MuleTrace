"""Tests for Phase 2 SQLite database setup, ORM models, and duplicate handling."""

from datetime import datetime, timezone
import pytest
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.database.connection import Base
from app.database.models import Account, Alert, Evidence, Transaction


@pytest.fixture()
def db_session(tmp_path):
    """Provide an isolated SQLite database session for each test."""
    db_file = tmp_path / "test_muletrace.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def test_tables_created(db_session) -> None:
    """All core tables should be created in SQLite."""
    inspector = inspect(db_session.bind)
    tables = set(inspector.get_table_names())
    assert {"accounts", "transactions", "alerts", "evidence"}.issubset(tables)


def test_insert_and_retrieve_records(db_session) -> None:
    """Should insert and retrieve Account, Transaction, Alert, and Evidence records."""
    acc1 = Account(account_id="ACC001", account_holder="Demo Sender", account_type="SAVINGS")
    acc2 = Account(account_id="ACC002", account_holder="Demo Receiver", account_type="SAVINGS")
    db_session.add_all([acc1, acc2])
    db_session.commit()

    tx = Transaction(
        transaction_id="TX001",
        sender_account="ACC001",
        receiver_account="ACC002",
        amount=15000.0,
        timestamp=datetime(2026, 12, 30, 10, 30, tzinfo=timezone.utc),
        channel="UPI",
    )
    db_session.add(tx)
    db_session.commit()

    alert = Alert(
        alert_id="ALT001",
        account_id="ACC002",
        risk_score=82.5,
        risk_level="HIGH",
        signals=["Rapid pass-through transfer"],
        model_version="v1",
    )
    db_session.add(alert)
    db_session.commit()

    ev = Evidence(
        evidence_id="EV001",
        alert_id="ALT001",
        evidence_type="TRANSACTION_PATTERN",
        related_transaction_ids=["TX001"],
        description="Funds received via UPI and flagged for review.",
    )
    db_session.add(ev)
    db_session.commit()

    fetched_tx = db_session.get(Transaction, "TX001")
    assert fetched_tx is not None
    assert fetched_tx.amount == 15000.0
    assert fetched_tx.sender_account == "ACC001"

    fetched_alert = db_session.get(Alert, "ALT001")
    assert fetched_alert is not None
    assert fetched_alert.risk_level == "HIGH"
    assert len(fetched_alert.evidence_items) == 1
    assert fetched_alert.evidence_items[0].related_transaction_ids == ["TX001"]


def test_duplicate_transaction_id_raises_integrity_error(db_session) -> None:
    """Inserting a duplicate transaction_id should raise IntegrityError."""
    db_session.add_all([Account(account_id="ACC001"), Account(account_id="ACC002")])
    db_session.commit()

    tx1 = Transaction(
        transaction_id="TX_DUP",
        sender_account="ACC001",
        receiver_account="ACC002",
        amount=500.0,
        timestamp=datetime(2026, 12, 30, 11, 0, tzinfo=timezone.utc),
    )
    tx2 = Transaction(
        transaction_id="TX_DUP",
        sender_account="ACC001",
        receiver_account="ACC002",
        amount=500.0,
        timestamp=datetime(2026, 12, 30, 11, 0, tzinfo=timezone.utc),
    )
    db_session.add(tx1)
    db_session.commit()

    db_session.add(tx2)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

