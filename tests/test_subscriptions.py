import json

import pytest
from rest_framework import status

from apps.subscriptions.models import Subscription
from tests.factories import UserFactory

WEBHOOK_URL = "/webhooks/stripe/"


# ── Subscription auto-creation ────────────────────────────────────────────────

@pytest.mark.django_db
class TestSubscriptionAutoCreation:
    def test_subscription_created_on_user_register(self, api_client):
        res = api_client.post(
            "/auth/register/",
            {"email": "newsub@example.com", "password": "strongpass1"},
        )
        assert res.status_code == status.HTTP_201_CREATED
        from apps.users.models import User
        user = User.objects.get(email="newsub@example.com")
        assert hasattr(user, "subscription")
        assert user.subscription.status == Subscription.STATUS_TRIALING

    def test_subscription_not_duplicated_on_update(self, db):
        user = UserFactory()
        count_before = Subscription.objects.filter(user=user).count()
        user.phone = "+5511000000000"
        user.save()
        count_after = Subscription.objects.filter(user=user).count()
        assert count_before == count_after == 1


# ── HasActiveSubscription permission ──────────────────────────────────────────

@pytest.mark.django_db
class TestHasActiveSubscription:
    def _make_user_with_status(self, sub_status):
        user = UserFactory()
        user.subscription.status = sub_status
        user.subscription.save()
        return user

    def test_trialing_is_active(self):
        from core.permissions import HasActiveSubscription
        user = self._make_user_with_status(Subscription.STATUS_TRIALING)
        perm = HasActiveSubscription()

        class FakeRequest:
            pass

        req = FakeRequest()
        req.user = user
        assert perm.has_permission(req, None) is True

    def test_active_is_active(self):
        from core.permissions import HasActiveSubscription
        user = self._make_user_with_status(Subscription.STATUS_ACTIVE)
        perm = HasActiveSubscription()

        class FakeRequest:
            pass

        req = FakeRequest()
        req.user = user
        assert perm.has_permission(req, None) is True

    def test_canceled_is_not_active(self):
        from core.permissions import HasActiveSubscription
        user = self._make_user_with_status(Subscription.STATUS_CANCELED)
        perm = HasActiveSubscription()

        class FakeRequest:
            pass

        req = FakeRequest()
        req.user = user
        assert perm.has_permission(req, None) is False

    def test_past_due_is_not_active(self):
        from core.permissions import HasActiveSubscription
        user = self._make_user_with_status(Subscription.STATUS_PAST_DUE)
        perm = HasActiveSubscription()

        class FakeRequest:
            pass

        req = FakeRequest()
        req.user = user
        assert perm.has_permission(req, None) is False


# ── Stripe Webhook ────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestStripeWebhook:
    def _post_event(self, api_client, event_type, data_object):
        payload = {"type": event_type, "data": {"object": data_object}}
        return api_client.post(
            WEBHOOK_URL,
            data=json.dumps(payload),
            content_type="application/json",
        )

    def test_subscription_updated_changes_status(self, api_client, db):
        user = UserFactory()
        sub = user.subscription
        sub.stripe_subscription_id = "sub_test123"
        sub.save()

        res = self._post_event(
            api_client,
            "customer.subscription.updated",
            {"id": "sub_test123", "status": "active", "current_period_end": 9999999999},
        )
        assert res.status_code == status.HTTP_200_OK
        sub.refresh_from_db()
        assert sub.status == Subscription.STATUS_ACTIVE

    def test_subscription_updated_past_due(self, api_client, db):
        user = UserFactory()
        sub = user.subscription
        sub.stripe_subscription_id = "sub_pastdue"
        sub.save()

        self._post_event(
            api_client,
            "customer.subscription.updated",
            {"id": "sub_pastdue", "status": "past_due", "current_period_end": 9999999999},
        )
        sub.refresh_from_db()
        assert sub.status == Subscription.STATUS_PAST_DUE

    def test_invoice_paid_sets_active(self, api_client, db):
        user = UserFactory()
        sub = user.subscription
        sub.status = Subscription.STATUS_PAST_DUE
        sub.stripe_customer_id = "cus_invoice123"
        sub.save()

        res = self._post_event(
            api_client,
            "invoice.paid",
            {"customer": "cus_invoice123"},
        )
        assert res.status_code == status.HTTP_200_OK
        sub.refresh_from_db()
        assert sub.status == Subscription.STATUS_ACTIVE

    def test_unknown_event_returns_200(self, api_client, db):
        res = self._post_event(api_client, "some.unknown.event", {})
        assert res.status_code == status.HTTP_200_OK

    def test_invalid_json_returns_400(self, api_client):
        res = api_client.post(
            WEBHOOK_URL,
            data="not-json",
            content_type="application/json",
        )
        assert res.status_code == status.HTTP_400_BAD_REQUEST
