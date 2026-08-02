from cashando.db.base import Base
import cashando.models  # noqa: F401


def test_metadata_contains_all_domains() -> None:
    expected = {
        "users", "bank_accounts", "statements", "movements", "monthly_periods",
        "reports", "period_charges", "pending_actions", "outbox_events",
    }
    assert expected.issubset(Base.metadata.tables)
    assert len(Base.metadata.tables) >= 60


def test_critical_uniques_exist() -> None:
    assert "reports" in Base.metadata.tables
    report = Base.metadata.tables["reports"]
    assert any({"monthly_period_id"} == {c.name for c in constraint.columns}
               for constraint in report.constraints if hasattr(constraint, "columns"))
