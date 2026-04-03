from decimal import Decimal

import pytest
from rest_framework import status

from tests.factories import AccountFactory, CreditCardFactory, TransactionFactory, UserFactory

MONTHLY_URL = "/reports/monthly/"
ANNUAL_URL = "/reports/annual/"
BY_CATEGORY_URL = "/reports/by-category/"
CASH_FLOW_URL = "/reports/cash-flow/"
FORECAST_URL = "/reports/credit-card-forecast/"
EXPORT_URL = "/reports/export/"


@pytest.fixture
def active_user(db):
    return UserFactory()


@pytest.fixture
def active_client(active_user):
    from rest_framework.test import APIClient
    client = APIClient()
    client.force_authenticate(user=active_user)
    return client


@pytest.fixture
def account(active_user):
    return AccountFactory(user=active_user)


@pytest.fixture
def card(active_user):
    return CreditCardFactory(user=active_user, due_day=5)


# ── Monthly summary ───────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestMonthlyReport:
    def test_empty_returns_empty_dict(self, active_client):
        res = active_client.get(MONTHLY_URL)
        assert res.status_code == status.HTTP_200_OK
        assert res.data == {}

    def test_aggregates_by_month_and_type(self, active_client, active_user, account):
        TransactionFactory(user=active_user, account=account,
                           amount="100.00", type="expense", date="2026-01-10")
        TransactionFactory(user=active_user, account=account,
                           amount="200.00", type="income", date="2026-01-20",
                           payment_method="pix")
        TransactionFactory(user=active_user, account=account,
                           amount="50.00", type="expense", date="2026-02-05")

        res = active_client.get(MONTHLY_URL, {"year": "2026"})
        assert res.status_code == status.HTTP_200_OK
        assert "2026-01" in res.data
        assert res.data["2026-01"]["expense"] == "100.00"
        assert res.data["2026-01"]["income"] == "200.00"
        assert "2026-02" in res.data
        assert res.data["2026-02"]["expense"] == "50.00"

    def test_year_filter(self, active_client, active_user, account):
        TransactionFactory(user=active_user, account=account,
                           amount="999.00", type="expense", date="2025-06-01")
        TransactionFactory(user=active_user, account=account,
                           amount="100.00", type="expense", date="2026-03-01")

        res = active_client.get(MONTHLY_URL, {"year": "2026"})
        assert "2025-06" not in res.data
        assert "2026-03" in res.data

    def test_does_not_include_other_users_data(self, active_client, active_user, account):
        TransactionFactory(amount="500.00", type="expense", date="2026-01-01")  # other user
        TransactionFactory(user=active_user, account=account,
                           amount="100.00", type="expense", date="2026-01-01")

        res = active_client.get(MONTHLY_URL, {"year": "2026"})
        assert res.data["2026-01"]["expense"] == "100.00"  # NOT 600.00


# ── Annual summary ────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestAnnualReport:
    def test_returns_totals_by_type(self, active_client, active_user, account):
        TransactionFactory(user=active_user, account=account,
                           amount="100.00", type="expense", date="2026-01-01")
        TransactionFactory(user=active_user, account=account,
                           amount="300.00", type="income", date="2026-02-01",
                           payment_method="pix")

        res = active_client.get(ANNUAL_URL, {"year": "2026"})
        assert res.status_code == status.HTTP_200_OK
        assert res.data["expense"] == "100.00"
        assert res.data["income"] == "300.00"

    def test_unauthenticated_returns_401(self, api_client):
        res = api_client.get(ANNUAL_URL)
        assert res.status_code == status.HTTP_401_UNAUTHORIZED


# ── By category ───────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestByCategoryReport:
    def test_groups_by_category(self, active_client, active_user, account):
        from tests.factories import CategoryFactory
        cat = CategoryFactory(user=active_user)
        TransactionFactory(user=active_user, account=account,
                           amount="75.00", type="expense", category=cat, date="2026-01-01")
        TransactionFactory(user=active_user, account=account,
                           amount="25.00", type="expense", category=cat, date="2026-01-02")

        res = active_client.get(BY_CATEGORY_URL)
        assert res.status_code == status.HTTP_200_OK
        row = next((r for r in res.data if r["category_id"] == cat.pk), None)
        assert row is not None
        assert row["total"] == "100.00"

    def test_type_filter(self, active_client, active_user, account):
        TransactionFactory(user=active_user, account=account,
                           type="expense", amount="50.00", date="2026-01-01")
        TransactionFactory(user=active_user, account=account,
                           type="income", amount="200.00", date="2026-01-02",
                           payment_method="pix")

        res = active_client.get(BY_CATEGORY_URL, {"type": "income"})
        for row in res.data:
            assert row["type"] == "income"


# ── Cash flow ─────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestCashFlowReport:
    def test_groups_by_day(self, active_client, active_user, account):
        TransactionFactory(user=active_user, account=account,
                           amount="100.00", type="expense",
                           payment_method="pix", date="2026-01-15")
        TransactionFactory(user=active_user, account=account,
                           amount="50.00", type="expense",
                           payment_method="cash", date="2026-01-15")

        res = active_client.get(CASH_FLOW_URL,
                                {"date_from": "2026-01-01", "date_to": "2026-01-31"})
        assert res.status_code == status.HTTP_200_OK
        assert "2026-01-15" in res.data
        assert res.data["2026-01-15"]["expense"] == "150.00"

    def test_excludes_credit_card_transactions(self, active_client, active_user, card):
        TransactionFactory(user=active_user, payment_method="credit_card",
                           credit_card=card, account=None, amount="200.00",
                           type="expense", date="2026-01-10",
                           total_installments=1)
        TransactionFactory(user=active_user, account=AccountFactory(user=active_user),
                           payment_method="pix", amount="50.00",
                           type="expense", date="2026-01-10")

        res = active_client.get(CASH_FLOW_URL,
                                {"date_from": "2026-01-01", "date_to": "2026-01-31"})
        assert "2026-01-10" in res.data
        assert res.data["2026-01-10"]["expense"] == "50.00"  # NOT 250.00


# ── Credit card forecast ──────────────────────────────────────────────────────

@pytest.mark.django_db
class TestCreditCardForecast:
    def test_returns_unpaid_installments_by_month(self, active_client, active_user, card):
        # Create a credit card transaction with installments in future months
        res = active_client.post("/transactions/", {
            "description": "Sofa",
            "amount": "3000.00",
            "type": "expense",
            "payment_method": "credit_card",
            "credit_card": card.pk,
            "date": "2026-01-10",
            "total_installments": 3,
            "first_payment_month": "2026-02-01",
        })
        assert res.status_code == status.HTTP_201_CREATED

        from unittest.mock import patch
        from datetime import date

        # Mock today to be in Jan 2026 so the Feb/Mar/Apr installments are "future"
        with patch("apps.reports.views.date") as mock_date:
            mock_date.today.return_value = date(2026, 1, 15)
            mock_date.side_effect = lambda *a, **kw: date(*a, **kw)
            res = active_client.get(FORECAST_URL, {"months_ahead": 4})

        assert res.status_code == status.HTTP_200_OK
        months = [row["month"] for row in res.data]
        assert "2026-02" in months
        assert "2026-03" in months
        assert "2026-04" in months

    def test_filter_by_credit_card(self, active_client, active_user):
        card1 = CreditCardFactory(user=active_user, due_day=5)
        card2 = CreditCardFactory(user=active_user, due_day=10)

        active_client.post("/transactions/", {
            "description": "Card1 Purchase",
            "amount": "200.00",
            "type": "expense",
            "payment_method": "credit_card",
            "credit_card": card1.pk,
            "date": "2026-01-10",
            "total_installments": 2,
            "first_payment_month": "2026-02-01",
        })
        active_client.post("/transactions/", {
            "description": "Card2 Purchase",
            "amount": "400.00",
            "type": "expense",
            "payment_method": "credit_card",
            "credit_card": card2.pk,
            "date": "2026-01-10",
            "total_installments": 2,
            "first_payment_month": "2026-02-01",
        })

        from unittest.mock import patch
        from datetime import date

        with patch("apps.reports.views.date") as mock_date:
            mock_date.today.return_value = date(2026, 1, 15)
            mock_date.side_effect = lambda *a, **kw: date(*a, **kw)
            res = active_client.get(FORECAST_URL, {"credit_card_id": card1.pk, "months_ahead": 3})

        assert res.status_code == status.HTTP_200_OK
        # card1 installment = 100.00 per month; card2 should not be included
        for row in res.data:
            assert Decimal(row["total_due"]) <= Decimal("100.00")


# ── Export ────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestExport:
    def test_export_xlsx_returns_task_id(self, active_client):
        res = active_client.post(EXPORT_URL, {"format": "xlsx"})
        assert res.status_code == status.HTTP_202_ACCEPTED
        assert "task_id" in res.data

    def test_export_pdf_returns_task_id(self, active_client):
        res = active_client.post(EXPORT_URL, {"format": "pdf"})
        assert res.status_code == status.HTTP_202_ACCEPTED
        assert "task_id" in res.data

    def test_invalid_format_returns_400(self, active_client):
        res = active_client.post(EXPORT_URL, {"format": "csv"})
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_poll_completed_task(self, active_client, active_user, account):
        TransactionFactory(user=active_user, account=account,
                           amount="99.99", type="expense", date="2026-01-01")

        res = active_client.post(EXPORT_URL, {"format": "xlsx"})
        task_id = res.data["task_id"]

        poll_res = active_client.get(f"/reports/export/{task_id}/")
        assert poll_res.status_code == status.HTTP_200_OK
        assert poll_res.data["status"] == "complete"
        assert "download_url" in poll_res.data
