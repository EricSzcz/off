from datetime import date
from decimal import Decimal

from django.db.models import Sum
from django.db.models.functions import TruncDay, TruncMonth
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet

from apps.transactions.models import Installment, Transaction
from core.permissions import HasActiveSubscription

from .tasks import export_report


def _fmt(value):
    """Format a Sum result as a 2-decimal string, safe for SQLite (int) and PostgreSQL (Decimal)."""
    if value is None:
        return "0.00"
    return f"{Decimal(str(value)):.2f}"


class ReportViewSet(GenericViewSet):
    permission_classes = [HasActiveSubscription]

    def _base_qs(self, request):
        return Transaction.objects.filter(user=request.user)

    @action(detail=False, methods=["get"], url_path="monthly")
    def monthly(self, request):
        year = request.query_params.get("year")
        qs = self._base_qs(request)
        if year:
            qs = qs.filter(date__year=year)
        rows = (
            qs.annotate(month=TruncMonth("date"))
            .values("month", "type")
            .annotate(total=Sum("amount"))
            .order_by("month", "type")
        )
        result = {}
        for row in rows:
            key = row["month"].strftime("%Y-%m") if row["month"] else ""
            result.setdefault(key, {"income": "0.00", "expense": "0.00", "transfer": "0.00"})
            result[key][row["type"]] = _fmt(row["total"])
        return Response(result)

    @action(detail=False, methods=["get"], url_path="annual")
    def annual(self, request):
        year = request.query_params.get("year")
        qs = self._base_qs(request)
        if year:
            qs = qs.filter(date__year=year)
        totals = qs.values("type").annotate(total=Sum("amount"))
        result = {row["type"]: _fmt(row["total"]) for row in totals}
        return Response(result)

    @action(detail=False, methods=["get"], url_path="by-category")
    def by_category(self, request):
        qs = self._base_qs(request)
        if date_from := request.query_params.get("date_from"):
            qs = qs.filter(date__gte=date_from)
        if date_to := request.query_params.get("date_to"):
            qs = qs.filter(date__lte=date_to)
        if tx_type := request.query_params.get("type"):
            qs = qs.filter(type=tx_type)
        rows = (
            qs.values("category__id", "category__name", "type")
            .annotate(total=Sum("amount"))
            .order_by("-total")
        )
        result = [
            {
                "category_id": r["category__id"],
                "category_name": r["category__name"] or "Uncategorized",
                "type": r["type"],
                "total": _fmt(r["total"]),
            }
            for r in rows
        ]
        return Response(result)

    @action(detail=False, methods=["get"], url_path="cash-flow")
    def cash_flow(self, request):
        qs = self._base_qs(request).exclude(payment_method=Transaction.PM_CREDIT_CARD)
        if date_from := request.query_params.get("date_from"):
            qs = qs.filter(date__gte=date_from)
        if date_to := request.query_params.get("date_to"):
            qs = qs.filter(date__lte=date_to)
        rows = (
            qs.annotate(day=TruncDay("date"))
            .values("day", "type")
            .annotate(total=Sum("amount"))
            .order_by("day", "type")
        )
        result = {}
        for row in rows:
            key = row["day"].strftime("%Y-%m-%d") if row["day"] else ""
            result.setdefault(key, {"income": "0.00", "expense": "0.00"})
            if row["type"] in result[key]:
                result[key][row["type"]] = _fmt(row["total"])
        return Response(result)

    @action(detail=False, methods=["get"], url_path="credit-card-forecast")
    def credit_card_forecast(self, request):
        from dateutil.relativedelta import relativedelta

        credit_card_id = request.query_params.get("credit_card_id")
        months_ahead = int(request.query_params.get("months_ahead", 3))
        today = date.today()
        cutoff = today + relativedelta(months=months_ahead)
        qs = Installment.objects.filter(
            transaction__user=request.user,
            is_paid=False,
            due_date__gte=today,
            due_date__lte=cutoff,
        )
        if credit_card_id:
            qs = qs.filter(transaction__credit_card_id=credit_card_id)
        rows = (
            qs.annotate(month=TruncMonth("due_date"))
            .values("month")
            .annotate(total=Sum("amount"))
            .order_by("month")
        )
        result = [
            {"month": row["month"].strftime("%Y-%m"), "total_due": _fmt(row["total"])}
            for row in rows
        ]
        return Response(result)

    @action(detail=False, methods=["post"], url_path="export")
    def export(self, request):
        fmt = request.data.get("format", "xlsx")
        if fmt not in ("xlsx", "pdf"):
            return Response(
                {"detail": "format must be 'xlsx' or 'pdf'."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        task = export_report.delay(
            user_id=request.user.pk,
            fmt=fmt,
            date_from=request.data.get("date_from"),
            date_to=request.data.get("date_to"),
        )
        return Response({"task_id": task.id}, status=status.HTTP_202_ACCEPTED)

    @action(detail=False, methods=["get"], url_path=r"export/(?P<task_id>[^/.]+)")
    def export_status(self, request, task_id=None):
        from celery.result import AsyncResult

        result = AsyncResult(task_id)
        if result.state == "PENDING":
            return Response({"status": "pending"})
        if result.state == "FAILURE":
            return Response(
                {"status": "failed", "detail": str(result.info)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        if result.state == "SUCCESS":
            return Response({"status": "complete", **result.result})
        return Response({"status": result.state.lower()})
