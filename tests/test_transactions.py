from datetime import date
from decimal import Decimal

import pytest
from rest_framework import status

from apps.transactions.models import Installment, Transaction
from tests.factories import (
    AccountFactory,
    CategoryFactory,
    CreditCardFactory,
    TransactionFactory,
    UserFactory,
)

TRANSACTIONS_URL = "/transactions/"


def tx_detail(pk):
    return f"/transactions/{pk}/"


def pay_installment_url(tx_pk, number):
    return f"/transactions/{tx_pk}/installments/{number}/pay/"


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


# ── Serializer validation ──────────────────────────────────────────────────────

@pytest.mark.django_db
class TestTransactionValidation:
    def test_credit_card_pm_requires_credit_card_field(self, active_client, active_user):
        payload = {
            "description": "Laptop",
            "amount": "2999.00",
            "type": "expense",
            "payment_method": "credit_card",
            "date": "2026-01-15",
            "total_installments": 1,
            # credit_card intentionally missing
        }
        res = active_client.post(TRANSACTIONS_URL, payload)
        assert res.status_code == status.HTTP_400_BAD_REQUEST
        assert "credit_card" in res.data

    def test_credit_card_pm_rejects_account_field(self, active_client, active_user, account, card):
        payload = {
            "description": "Phone",
            "amount": "1000.00",
            "type": "expense",
            "payment_method": "credit_card",
            "credit_card": card.pk,
            "account": account.pk,  # must be empty
            "date": "2026-01-15",
        }
        res = active_client.post(TRANSACTIONS_URL, payload)
        assert res.status_code == status.HTTP_400_BAD_REQUEST
        assert "account" in res.data

    def test_non_credit_card_pm_requires_account(self, active_client, active_user):
        payload = {
            "description": "Grocery",
            "amount": "50.00",
            "type": "expense",
            "payment_method": "pix",
            "date": "2026-01-15",
            # account missing
        }
        res = active_client.post(TRANSACTIONS_URL, payload)
        assert res.status_code == status.HTTP_400_BAD_REQUEST
        assert "account" in res.data

    def test_non_credit_card_rejects_credit_card_field(self, active_client, active_user, account, card):
        payload = {
            "description": "Grocery",
            "amount": "50.00",
            "type": "expense",
            "payment_method": "cash",
            "account": account.pk,
            "credit_card": card.pk,  # must be empty
            "date": "2026-01-15",
        }
        res = active_client.post(TRANSACTIONS_URL, payload)
        assert res.status_code == status.HTTP_400_BAD_REQUEST
        assert "credit_card" in res.data

    def test_installments_gt1_requires_first_payment_month(self, active_client, active_user, card):
        payload = {
            "description": "TV",
            "amount": "3000.00",
            "type": "expense",
            "payment_method": "credit_card",
            "credit_card": card.pk,
            "date": "2026-01-15",
            "total_installments": 3,
            # first_payment_month missing
        }
        res = active_client.post(TRANSACTIONS_URL, payload)
        assert res.status_code == status.HTTP_400_BAD_REQUEST
        assert "first_payment_month" in res.data


# ── Cash/Pix transaction — no installments ────────────────────────────────────

@pytest.mark.django_db
class TestCashTransaction:
    def test_create_pix_transaction(self, active_client, active_user, account):
        payload = {
            "description": "Grocery",
            "amount": "120.50",
            "type": "expense",
            "payment_method": "pix",
            "account": account.pk,
            "date": "2026-01-20",
        }
        res = active_client.post(TRANSACTIONS_URL, payload)
        assert res.status_code == status.HTTP_201_CREATED
        assert res.data["installments"] == []

    def test_cash_transaction_creates_no_installments(self, active_client, active_user, account):
        payload = {
            "description": "Coffee",
            "amount": "10.00",
            "type": "expense",
            "payment_method": "cash",
            "account": account.pk,
            "date": "2026-01-21",
        }
        active_client.post(TRANSACTIONS_URL, payload)
        tx = Transaction.objects.get(description="Coffee", user=active_user)
        assert tx.installments.count() == 0


# ── Credit card installments ──────────────────────────────────────────────────

@pytest.mark.django_db
class TestInstallmentCreation:
    def _create_cc_transaction(self, active_client, card, amount, n, first_month):
        return active_client.post(TRANSACTIONS_URL, {
            "description": "Big Purchase",
            "amount": str(amount),
            "type": "expense",
            "payment_method": "credit_card",
            "credit_card": card.pk,
            "date": "2026-01-10",
            "total_installments": n,
            "first_payment_month": first_month,
        })

    def test_3_installments_created(self, active_client, active_user, card):
        res = self._create_cc_transaction(active_client, card, "300.00", 3, "2026-02-01")
        assert res.status_code == status.HTTP_201_CREATED
        tx = Transaction.objects.get(pk=res.data["id"])
        assert tx.installments.count() == 3

    def test_installment_amounts_sum_to_total(self, active_client, active_user, card):
        res = self._create_cc_transaction(active_client, card, "100.00", 3, "2026-02-01")
        tx = Transaction.objects.get(pk=res.data["id"])
        total = sum(i.amount for i in tx.installments.all())
        assert total == Decimal("100.00")

    def test_remainder_cents_go_to_first_installment(self, active_client, active_user, card):
        # R$100.01 / 3 = 33.34 (first) + 33.33 + 33.34 — no, let's check precisely
        # 10001 cents / 3 = 3333 base, remainder 2 → first = 3335 = R$33.35
        res = self._create_cc_transaction(active_client, card, "100.01", 3, "2026-02-01")
        tx = Transaction.objects.get(pk=res.data["id"])
        installments = list(tx.installments.order_by("number"))
        # remainder = 10001 % 3 = 2 cents → first gets 3333 + 2 = 3335 = 33.35
        assert installments[0].amount == Decimal("33.35")
        assert installments[1].amount == Decimal("33.33")
        assert installments[2].amount == Decimal("33.33")

    def test_due_dates_increment_monthly(self, active_client, active_user):
        # card with due_day=5
        card = CreditCardFactory(user=active_user, due_day=5)
        res = self._create_cc_transaction(active_client, card, "300.00", 3, "2026-03-01")
        tx = Transaction.objects.get(pk=res.data["id"])
        installments = list(tx.installments.order_by("number"))
        assert installments[0].due_date == date(2026, 3, 5)
        assert installments[1].due_date == date(2026, 4, 5)
        assert installments[2].due_date == date(2026, 5, 5)

    def test_due_day_clamped_to_end_of_short_month(self, active_client, active_user):
        # due_day=31 → February should become Feb 28 (2026 is not a leap year)
        card = CreditCardFactory(user=active_user, due_day=31)
        res = self._create_cc_transaction(active_client, card, "200.00", 2, "2026-02-01")
        tx = Transaction.objects.get(pk=res.data["id"])
        installments = list(tx.installments.order_by("number"))
        assert installments[0].due_date == date(2026, 2, 28)  # Feb 28
        assert installments[1].due_date == date(2026, 3, 31)  # March 31

    def test_single_installment_no_installment_rows(self, active_client, active_user, card):
        res = active_client.post(TRANSACTIONS_URL, {
            "description": "Single",
            "amount": "50.00",
            "type": "expense",
            "payment_method": "credit_card",
            "credit_card": card.pk,
            "date": "2026-01-10",
            "total_installments": 1,
        })
        assert res.status_code == status.HTTP_201_CREATED
        tx = Transaction.objects.get(pk=res.data["id"])
        assert tx.installments.count() == 0


# ── List and filters ───────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestTransactionFilters:
    def test_only_returns_own_transactions(self, active_client, active_user, account):
        TransactionFactory(user=active_user, account=account, date="2026-01-01")
        TransactionFactory(date="2026-01-01")  # other user

        res = active_client.get(TRANSACTIONS_URL)
        assert res.status_code == status.HTTP_200_OK
        assert len(res.data) == 1

    def test_filter_by_date_range(self, active_client, active_user, account):
        TransactionFactory(user=active_user, account=account, date="2026-01-01")
        TransactionFactory(user=active_user, account=account, date="2026-02-01")
        TransactionFactory(user=active_user, account=account, date="2026-03-01")

        res = active_client.get(TRANSACTIONS_URL, {"date_from": "2026-01-15", "date_to": "2026-02-28"})
        assert res.status_code == status.HTTP_200_OK
        assert len(res.data) == 1
        assert res.data[0]["date"] == "2026-02-01"

    def test_filter_by_type(self, active_client, active_user, account):
        TransactionFactory(user=active_user, account=account, type="expense", date="2026-01-01")
        TransactionFactory(user=active_user, account=account, type="income", date="2026-01-02",
                           payment_method="pix")

        res = active_client.get(TRANSACTIONS_URL, {"type": "income"})
        assert len(res.data) == 1
        assert res.data[0]["type"] == "income"

    def test_filter_by_payment_method(self, active_client, active_user, account):
        TransactionFactory(user=active_user, account=account, payment_method="pix", date="2026-01-01")
        TransactionFactory(user=active_user, account=account, payment_method="cash", date="2026-01-02")

        res = active_client.get(TRANSACTIONS_URL, {"payment_method": "cash"})
        assert len(res.data) == 1
        assert res.data[0]["payment_method"] == "cash"

    def test_filter_by_category(self, active_client, active_user, account):
        cat = CategoryFactory(user=active_user)
        TransactionFactory(user=active_user, account=account, category=cat, date="2026-01-01")
        TransactionFactory(user=active_user, account=account, date="2026-01-02")

        res = active_client.get(TRANSACTIONS_URL, {"category": cat.pk})
        assert len(res.data) == 1
        assert res.data[0]["category"] == cat.pk


# ── CRUD ──────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestTransactionCRUD:
    def test_other_users_transaction_is_404(self, active_client):
        other_tx = TransactionFactory()
        res = active_client.get(tx_detail(other_tx.pk))
        assert res.status_code == status.HTTP_404_NOT_FOUND

    def test_update_description(self, active_client, active_user, account):
        tx = TransactionFactory(user=active_user, account=account)
        res = active_client.patch(tx_detail(tx.pk), {"description": "Updated"})
        assert res.status_code == status.HTTP_200_OK
        tx.refresh_from_db()
        assert tx.description == "Updated"

    def test_delete_transaction(self, active_client, active_user, account):
        tx = TransactionFactory(user=active_user, account=account)
        res = active_client.delete(tx_detail(tx.pk))
        assert res.status_code == status.HTTP_204_NO_CONTENT
        assert not Transaction.objects.filter(pk=tx.pk).exists()


# ── Pay installment ────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestPayInstallment:
    def _create_cc_tx(self, active_client, card):
        res = active_client.post(TRANSACTIONS_URL, {
            "description": "Watch",
            "amount": "200.00",
            "type": "expense",
            "payment_method": "credit_card",
            "credit_card": card.pk,
            "date": "2026-01-10",
            "total_installments": 2,
            "first_payment_month": "2026-02-01",
        })
        return res.data["id"]

    def test_mark_installment_as_paid(self, active_client, active_user, card):
        tx_pk = self._create_cc_tx(active_client, card)
        res = active_client.patch(pay_installment_url(tx_pk, 1))
        assert res.status_code == status.HTTP_200_OK
        assert res.data["is_paid"] is True
        assert res.data["paid_at"] is not None

    def test_paying_already_paid_installment_returns_400(self, active_client, active_user, card):
        tx_pk = self._create_cc_tx(active_client, card)
        active_client.patch(pay_installment_url(tx_pk, 1))
        res = active_client.patch(pay_installment_url(tx_pk, 1))
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_nonexistent_installment_returns_404(self, active_client, active_user, card):
        tx_pk = self._create_cc_tx(active_client, card)
        res = active_client.patch(pay_installment_url(tx_pk, 99))
        assert res.status_code == status.HTTP_404_NOT_FOUND

    def test_cannot_pay_installment_on_other_users_transaction(self, active_client):
        other_card = CreditCardFactory()
        other_tx = Transaction.objects.create(
            user=other_card.user,
            description="Other",
            amount=100,
            type="expense",
            payment_method="credit_card",
            credit_card=other_card,
            date="2026-01-10",
            total_installments=2,
            first_payment_month="2026-02-01",
        )
        # Signal already created installments — just use installment #1
        inst_number = other_tx.installments.first().number
        res = active_client.patch(pay_installment_url(other_tx.pk, inst_number))
        assert res.status_code == status.HTTP_404_NOT_FOUND
