"""Business rules of the notification service (UC-16)."""

from datetime import timedelta
from unittest.mock import create_autospec
from uuid import uuid4

import pytest

from app.domain.access_policy import AccessPolicy
from app.domain.actor import Actor
from app.domain.enums import Role
from app.domain.errors import Forbidden, NotFound
from app.domain.notification import HoldWarning
from app.domain.policy_parameters import DEFAULT_POLICY, PolicyParameters
from app.services.notification_service import NotificationRepository, NotificationService


def test_hold_warning_query_uses_server_time_and_policy(frozen_clock):
    recipient = Actor(uuid4(), Role.PLAYER)
    lead_time = timedelta(minutes=15)
    now = frozen_clock.now()
    deadline = now + lead_time
    store = create_autospec(NotificationRepository, instance=True, spec_set=True)
    warnings = [HoldWarning(post_id=6, post_title="Doubles", expires_at=deadline)]
    store.holds_expiring_between.return_value = warnings
    service = NotificationService(
        store, AccessPolicy(), frozen_clock, PolicyParameters(hold_expiry_warning=lead_time)
    )

    assert service.hold_warnings(recipient) == (warnings, now)
    store.holds_expiring_between.assert_called_once_with(recipient.account_id, now, deadline)


def test_open_uses_the_recipient_and_current_time_and_hides_missing_notification(frozen_clock):
    recipient = Actor(uuid4(), Role.PLAYER)
    store = create_autospec(NotificationRepository, instance=True, spec_set=True)
    store.mark_read.return_value = None
    service = NotificationService(store, AccessPolicy(), frozen_clock, DEFAULT_POLICY)

    with pytest.raises(NotFound):
        service.open(recipient, 6)

    store.mark_read.assert_called_once_with(recipient.account_id, 6, frozen_clock.now())


def test_admin_is_rejected_before_notification_data_is_read(frozen_clock):
    admin = Actor(uuid4(), Role.ADMIN)
    store = create_autospec(NotificationRepository, instance=True, spec_set=True)
    service = NotificationService(store, AccessPolicy(), frozen_clock, DEFAULT_POLICY)

    with pytest.raises(Forbidden):
        service.hold_warnings(admin)

    store.holds_expiring_between.assert_not_called()
