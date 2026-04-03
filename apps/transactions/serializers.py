from rest_framework import serializers

from .models import Installment, Transaction


class InstallmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Installment
        fields = ("id", "number", "amount", "due_date", "is_paid", "paid_at")
        read_only_fields = ("id", "number", "amount", "due_date", "paid_at")


class TransactionSerializer(serializers.ModelSerializer):
    installments = InstallmentSerializer(many=True, read_only=True)

    class Meta:
        model = Transaction
        fields = (
            "id",
            "description",
            "amount",
            "type",
            "payment_method",
            "category",
            "account",
            "credit_card",
            "date",
            "notes",
            "total_installments",
            "first_payment_month",
            "created_at",
            "installments",
        )
        read_only_fields = ("id", "created_at", "installments")

    def validate(self, attrs):
        pm = attrs.get("payment_method", getattr(self.instance, "payment_method", None))
        account = attrs.get("account", getattr(self.instance, "account", None))
        credit_card = attrs.get("credit_card", getattr(self.instance, "credit_card", None))
        total_installments = attrs.get(
            "total_installments", getattr(self.instance, "total_installments", 1)
        )
        first_payment_month = attrs.get(
            "first_payment_month", getattr(self.instance, "first_payment_month", None)
        )

        if pm == Transaction.PM_CREDIT_CARD:
            if not credit_card:
                raise serializers.ValidationError(
                    {"credit_card": "credit_card is required for credit card transactions."}
                )
            if account:
                raise serializers.ValidationError(
                    {"account": "account must be empty for credit card transactions."}
                )
            if total_installments > 1 and not first_payment_month:
                raise serializers.ValidationError(
                    {"first_payment_month": "first_payment_month is required when total_installments > 1."}
                )
        else:
            if not account:
                raise serializers.ValidationError(
                    {"account": "account is required for non-credit-card transactions."}
                )
            if credit_card:
                raise serializers.ValidationError(
                    {"credit_card": "credit_card must be empty for non-credit-card transactions."}
                )

        return attrs
