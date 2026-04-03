from django.conf import settings
from django.db import models


class Category(models.Model):
    TYPE_INCOME = "income"
    TYPE_EXPENSE = "expense"

    TYPE_CHOICES = [
        (TYPE_INCOME, "Income"),
        (TYPE_EXPENSE, "Expense"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="categories",
    )
    name = models.CharField(max_length=100)
    type = models.CharField(max_length=10, choices=TYPE_CHOICES)
    icon = models.CharField(max_length=50, blank=True)
    color = models.CharField(max_length=7, default="#000000")
    is_system = models.BooleanField(default=False)

    class Meta:
        ordering = ["type", "name"]
        verbose_name_plural = "categories"

    def __str__(self):
        prefix = "[system]" if self.is_system else self.user.email if self.user else ""
        return f"{prefix} {self.name} ({self.type})"
