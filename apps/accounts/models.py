from django.conf import settings
from django.db import models


class Account(models.Model):
    TYPE_CHECKING = "checking"
    TYPE_SAVINGS = "savings"
    TYPE_CASH = "cash"
    TYPE_INVESTMENT = "investment"

    TYPE_CHOICES = [
        (TYPE_CHECKING, "Checking"),
        (TYPE_SAVINGS, "Savings"),
        (TYPE_CASH, "Cash"),
        (TYPE_INVESTMENT, "Investment"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="accounts",
    )
    name = models.CharField(max_length=100)
    bank_name = models.CharField(max_length=100, blank=True)
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, default=TYPE_CHECKING)
    balance = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    color = models.CharField(max_length=7, default="#000000")
    icon = models.CharField(max_length=50, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.email} — {self.name}"


class CreditCard(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="credit_cards",
    )
    name = models.CharField(max_length=100)
    last_four_digits = models.CharField(max_length=4)
    credit_limit = models.DecimalField(max_digits=14, decimal_places=2)
    closing_day = models.PositiveSmallIntegerField(help_text="Day of month the bill closes (1–31)")
    due_day = models.PositiveSmallIntegerField(help_text="Day of month the bill is due (1–31)")
    color = models.CharField(max_length=7, default="#000000")
    icon = models.CharField(max_length=50, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.email} — {self.name} ****{self.last_four_digits}"
