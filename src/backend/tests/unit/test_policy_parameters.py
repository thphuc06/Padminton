from datetime import timedelta

import pytest

from app.domain.policy_parameters import DEFAULT_POLICY, PolicyParameters


def test_defaults_match_pa2_table_5_3a() -> None:
    assert DEFAULT_POLICY.slot_length == timedelta(minutes=60)
    assert DEFAULT_POLICY.cancellation_cutoff == timedelta(hours=6)
    assert DEFAULT_POLICY.max_hold_duration == timedelta(hours=48)
    assert DEFAULT_POLICY.min_hold_duration == timedelta(minutes=30)
    assert DEFAULT_POLICY.max_valid_holds_per_host == 2
    assert DEFAULT_POLICY.hold_expiry_warning == timedelta(minutes=30)
    assert DEFAULT_POLICY.soft_lock_duration == timedelta(minutes=15)


@pytest.mark.parametrize(
    "overrides",
    [
        {"min_hold_duration": timedelta(hours=49)},
        {"max_valid_holds_per_host": 0},
    ],
)
def test_inconsistent_parameters_are_rejected(overrides: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        PolicyParameters(**overrides)  # type: ignore[arg-type]
