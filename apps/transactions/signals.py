from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Transaction
from .services import create_installments


@receiver(post_save, sender=Transaction)
def handle_transaction_saved(sender, instance, created, **kwargs):
    """Create installments when a credit-card transaction is saved with N > 1 installments."""
    if instance.payment_method == Transaction.PM_CREDIT_CARD and instance.total_installments > 1:
        create_installments(instance)
