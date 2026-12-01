"""Policy parameters of PA2 Table 5.3a, kept in one place (PA3 DG-08, Section 4.2.3).

They are supplied centrally and never trusted from clients.
"""

from dataclasses import dataclass
from datetime import timedelta


@dataclass(frozen=True)
class PolicyParameters:
    slot_length: timedelta = timedelta(minutes=60)  # Δ
    cancellation_cutoff: timedelta = timedelta(hours=6)  # C
    max_hold_duration: timedelta = timedelta(hours=48)  # H
    min_hold_duration: timedelta = timedelta(minutes=30)  # Hmin
    max_valid_holds_per_host: int = 2  # L
    hold_expiry_warning: timedelta = timedelta(minutes=30)  # W
    soft_lock_duration: timedelta = timedelta(minutes=15)  # S

    def __post_init__(self) -> None:
        if self.min_hold_duration > self.max_hold_duration:
            raise ValueError("Hmin must not exceed H")
        if self.max_valid_holds_per_host < 1:
            raise ValueError("L must be at least 1")


DEFAULT_POLICY = PolicyParameters()


def get_policy_parameters() -> PolicyParameters:
    """FastAPI dependency for the policy parameters."""
    return DEFAULT_POLICY
