"""
Installment creation service.

Algorithm:
  - total_cents = round(transaction.amount * 100)
  - base_cents = total_cents // N
  - remainder_cents = total_cents % N  → added to installment #1
  - due dates start at first_payment_month with the credit card's due_day,
    then increment by 1 month per installment.
"""
from datetime import date
from decimal import Decimal

from dateutil.relativedelta import relativedelta

from .models import Installment


def create_installments(transaction) -> None:
    """
    Create Installment rows for a credit-card Transaction with N > 1 installments.
    Safe to call multiple times — deletes existing installments first.
    """
    if transaction.payment_method != "credit_card":
        return
    if transaction.total_installments <= 1:
        return
    if not transaction.first_payment_month or not transaction.credit_card:
        return

    # Clean up any previous installments (e.g. on update)
    Installment.objects.filter(transaction=transaction).delete()

    n = transaction.total_installments
    total_cents = round(transaction.amount * 100)
    base_cents = total_cents // n
    remainder_cents = total_cents % n

    due_day = transaction.credit_card.due_day

    # Normalise: field may be a date object or a "YYYY-MM-DD" string (e.g. direct model.create)
    fpm = transaction.first_payment_month
    if isinstance(fpm, str):
        from datetime import datetime
        fpm = datetime.strptime(fpm, "%Y-%m-%d").date()
    start_month = fpm.replace(day=1)

    installments = []
    for i in range(1, n + 1):
        # Distribute remainder to the first installment
        inst_cents = base_cents + (remainder_cents if i == 1 else 0)
        inst_amount = Decimal(inst_cents) / Decimal(100)

        # Compute due date: move to correct month then clamp day to last day of month
        target_month = start_month + relativedelta(months=i - 1)
        import calendar
        last_day = calendar.monthrange(target_month.year, target_month.month)[1]
        actual_day = min(due_day, last_day)
        due_date = date(target_month.year, target_month.month, actual_day)

        installments.append(
            Installment(
                transaction=transaction,
                number=i,
                amount=inst_amount,
                due_date=due_date,
                is_paid=False,
            )
        )

    Installment.objects.bulk_create(installments)
