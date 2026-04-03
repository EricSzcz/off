import logging

from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Subscription

logger = logging.getLogger(__name__)


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_subscription_for_new_user(sender, instance, created, **kwargs):
    """
    When a new User is created:
    1. Create a Stripe Customer (or skip if STRIPE_SECRET_KEY is not configured).
    2. Create a local Subscription record in 'trialing' status.
    """
    if not created:
        return

    if Subscription.objects.filter(user=instance).exists():
        return

    stripe_customer_id = ""

    stripe_key = getattr(settings, "STRIPE_SECRET_KEY", "")
    if stripe_key and not stripe_key.startswith("sk_test_fake"):
        try:
            import stripe

            stripe.api_key = stripe_key
            customer = stripe.Customer.create(email=instance.email)
            stripe_customer_id = customer.id
        except Exception as exc:
            logger.warning("Stripe customer creation failed for %s: %s", instance.email, exc)

    Subscription.objects.create(
        user=instance,
        status=Subscription.STATUS_TRIALING,
        stripe_customer_id=stripe_customer_id,
    )
