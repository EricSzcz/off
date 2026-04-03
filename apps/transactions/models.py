from django.conf import settings
from django.db import models


class Transaction(models.Model):
    # Types
    TYPE_INCOME = "income"
    TYPE_EXPENSE = "expense"
    TYPE_TRANSFER = "transfer"
    TYPE_CHOICES = [
        (TYPE_INCOME, "Income"),
        (TYPE_EXPENSE, "Expense"),
        (TYPE_TRANSFER, "Transfer"),
    ]

    # Payment methods
    PM_PIX = "pix"
    PM_CASH = "cash"
    PM_DEBIT = "debit"
    PM_CREDIT_CARD = "credit_card"
    PM_CHOICES = [
        (PM_PIX, "Pix"),
        (PM_CASH, "Cash"),
        (PM_DEBIT, "Debit"),
        (PM_CREDIT_CARD, "Credit Card"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="transactions",
    )
    description = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    type = models.CharField(max_length=10, choices=TYPE_CHOICES)
    payment_method = models.CharField(max_length=20, choices=PM_CHOICES)
    category = models.ForeignKey(
        "categories.Category",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="transactions",
    )
    account = models.ForeignKey(
        "accounts.Account",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="transactions",
    )
    credit_card = models.ForeignKey(
        "accounts.CreditCard",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="transactions",
    )
    date = models.DateField()
    notes = models.TextField(blank=True)
    total_installments = models.PositiveSmallIntegerField(default=1)
    first_payment_month = models.DateField(
        null=True,
        blank=True,
        help_text="Set to the first day of the desired month (YYYY-MM-01).",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-created_at"]

    def __str__(self):
        return f"{self.user.email} — {self.description} ({self.amount})"


class Installment(models.Model):
    transaction = models.ForeignKey(
        Transaction,
        on_delete=models.CASCADE,
        related_name="installments",
    )
    number = models.PositiveSmallIntegerField()
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    due_date = models.DateField()
    is_paid = models.BooleanField(default=False)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["number"]
        unique_together = [("transaction", "number")]

    def __str__(self):
        return f"Installment {self.number}/{self.transaction.total_installments} — {self.transaction.description}"
