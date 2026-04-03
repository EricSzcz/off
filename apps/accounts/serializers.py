from rest_framework import serializers

from .models import Account, CreditCard


class AccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = Account
        fields = (
            "id", "name", "bank_name", "type", "balance",
            "color", "icon", "is_active", "created_at",
        )
        read_only_fields = ("id", "created_at")


class CreditCardSerializer(serializers.ModelSerializer):
    class Meta:
        model = CreditCard
        fields = (
            "id", "name", "last_four_digits", "credit_limit",
            "closing_day", "due_day", "color", "icon", "is_active", "created_at",
        )
        read_only_fields = ("id", "created_at")
