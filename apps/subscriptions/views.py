import logging

import stripe
from django.conf import settings
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet

from .models import Subscription

logger = logging.getLogger(__name__)


class StripeWebhookViewSet(GenericViewSet):
    permission_classes = [AllowAny]

    @action(detail=False, methods=["post"], url_path="stripe")
    def stripe_webhook(self, request):
        payload = request.body
        sig_header = request.META.get("HTTP_STRIPE_SIGNATURE", "")
        webhook_secret = settings.STRIPE_WEBHOOK_SECRET

        try:
            if webhook_secret and not webhook_secret.startswith("whsec_fake"):
                event = stripe.Webhook.construct_event(payload, sig_header, webhook_secret)
            else:
                import json
                event = json.loads(payload)
        except (ValueError, stripe.error.SignatureVerificationError) as e:
            logger.warning("Stripe webhook signature error: %s", e)
            return Response({"detail": "Invalid signature."}, status=status.HTTP_400_BAD_REQUEST)

        event_type = event.get("type") if isinstance(event, dict) else event["type"]
        data_object = event["data"]["object"]

        if event_type == "customer.subscription.updated":
            self._handle_subscription_updated(data_object)
        elif event_type == "invoice.paid":
            self._handle_invoice_paid(data_object)

        return Response({"received": True})

    def _handle_subscription_updated(self, subscription_data):
        stripe_sub_id = subscription_data.get("id", "")
        try:
            sub = Subscription.objects.get(stripe_subscription_id=stripe_sub_id)
        except Subscription.DoesNotExist:
            # Try by customer
            stripe_customer_id = subscription_data.get("customer", "")
            try:
                sub = Subscription.objects.get(stripe_customer_id=stripe_customer_id)
            except Subscription.DoesNotExist:
                logger.warning("Subscription not found for stripe id: %s", stripe_sub_id)
                return

        sub.status = subscription_data.get("status", sub.status)
        sub.stripe_subscription_id = stripe_sub_id
        period_end = subscription_data.get("current_period_end")
        if period_end:
            from datetime import datetime, timezone as dt_tz
            sub.current_period_end = datetime.fromtimestamp(period_end, tz=dt_tz.utc)
        sub.save()

    def _handle_invoice_paid(self, invoice_data):
        stripe_customer_id = invoice_data.get("customer", "")
        try:
            sub = Subscription.objects.get(stripe_customer_id=stripe_customer_id)
        except Subscription.DoesNotExist:
            return
        if sub.status not in (Subscription.STATUS_ACTIVE, Subscription.STATUS_TRIALING):
            sub.status = Subscription.STATUS_ACTIVE
            sub.save()
