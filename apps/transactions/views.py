from django.utils import timezone
from rest_framework import mixins, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet

from core.permissions import HasActiveSubscription

from .models import Installment, Transaction
from .serializers import InstallmentSerializer, TransactionSerializer


class TransactionViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    GenericViewSet,
):
    serializer_class = TransactionSerializer
    permission_classes = [HasActiveSubscription]

    def get_queryset(self):
        qs = Transaction.objects.filter(user=self.request.user).select_related(
            "category", "account", "credit_card"
        ).prefetch_related("installments")

        params = self.request.query_params
        if date_from := params.get("date_from"):
            qs = qs.filter(date__gte=date_from)
        if date_to := params.get("date_to"):
            qs = qs.filter(date__lte=date_to)
        if tx_type := params.get("type"):
            qs = qs.filter(type=tx_type)
        if category := params.get("category"):
            qs = qs.filter(category_id=category)
        if payment_method := params.get("payment_method"):
            qs = qs.filter(payment_method=payment_method)

        return qs

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(
        detail=True,
        methods=["patch"],
        url_path=r"installments/(?P<installment_number>[0-9]+)/pay",
    )
    def pay_installment(self, request, pk=None, installment_number=None):
        transaction = self.get_object()
        try:
            installment = transaction.installments.get(number=installment_number)
        except Installment.DoesNotExist:
            return Response(
                {"detail": "Installment not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if installment.is_paid:
            return Response(
                {"detail": "Installment is already paid."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        installment.is_paid = True
        installment.paid_at = timezone.now()
        installment.save(update_fields=["is_paid", "paid_at"])

        return Response(InstallmentSerializer(installment).data)
