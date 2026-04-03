import pytest
from rest_framework import status

from apps.accounts.models import Account, CreditCard
from apps.subscriptions.models import Subscription
from tests.factories import AccountFactory, CreditCardFactory, UserFactory

ACCOUNTS_URL = "/accounts/"
CARDS_URL = "/credit-cards/"


def account_detail(pk):
    return f"/accounts/{pk}/"


def card_detail(pk):
    return f"/credit-cards/{pk}/"


@pytest.fixture
def active_user(db):
    user = UserFactory()
    # subscription is auto-created in trialing status (active)
    return user


@pytest.fixture
def active_client(active_user):
    from rest_framework.test import APIClient
    client = APIClient()
    client.force_authenticate(user=active_user)
    return client


@pytest.fixture
def inactive_user(db):
    user = UserFactory()
    user.subscription.status = Subscription.STATUS_CANCELED
    user.subscription.save()
    return user


@pytest.fixture
def inactive_client(inactive_user):
    from rest_framework.test import APIClient
    client = APIClient()
    client.force_authenticate(user=inactive_user)
    return client


# ── Account CRUD ──────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestAccountList:
    def test_returns_only_own_accounts(self, active_client, active_user):
        AccountFactory(user=active_user)
        AccountFactory(user=active_user)
        AccountFactory()  # another user's account

        res = active_client.get(ACCOUNTS_URL)
        assert res.status_code == status.HTTP_200_OK
        assert len(res.data) == 2

    def test_unauthenticated_returns_401(self, api_client):
        res = api_client.get(ACCOUNTS_URL)
        assert res.status_code == status.HTTP_401_UNAUTHORIZED

    def test_inactive_subscription_returns_403(self, inactive_client):
        res = inactive_client.get(ACCOUNTS_URL)
        assert res.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
class TestAccountCreate:
    def test_creates_account_scoped_to_user(self, active_client, active_user):
        payload = {"name": "My Checking", "type": "checking", "balance": "500.00", "color": "#000"}
        res = active_client.post(ACCOUNTS_URL, payload)
        assert res.status_code == status.HTTP_201_CREATED
        assert Account.objects.filter(user=active_user, name="My Checking").exists()

    def test_missing_name_returns_400(self, active_client):
        res = active_client.post(ACCOUNTS_URL, {"type": "checking"})
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_inactive_subscription_returns_403(self, inactive_client):
        res = inactive_client.post(ACCOUNTS_URL, {"name": "X", "type": "cash"})
        assert res.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
class TestAccountDetail:
    def test_retrieve_own_account(self, active_client, active_user):
        account = AccountFactory(user=active_user)
        res = active_client.get(account_detail(account.pk))
        assert res.status_code == status.HTTP_200_OK
        assert res.data["name"] == account.name

    def test_other_users_account_returns_404(self, active_client):
        other_account = AccountFactory()
        res = active_client.get(account_detail(other_account.pk))
        assert res.status_code == status.HTTP_404_NOT_FOUND

    def test_update_account(self, active_client, active_user):
        account = AccountFactory(user=active_user)
        res = active_client.patch(account_detail(account.pk), {"name": "Updated"})
        assert res.status_code == status.HTTP_200_OK
        account.refresh_from_db()
        assert account.name == "Updated"

    def test_delete_account(self, active_client, active_user):
        account = AccountFactory(user=active_user)
        res = active_client.delete(account_detail(account.pk))
        assert res.status_code == status.HTTP_204_NO_CONTENT
        assert not Account.objects.filter(pk=account.pk).exists()

    def test_cannot_update_other_users_account(self, active_client):
        other = AccountFactory()
        res = active_client.patch(account_detail(other.pk), {"name": "Hacked"})
        assert res.status_code == status.HTTP_404_NOT_FOUND


# ── CreditCard CRUD ───────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestCreditCardList:
    def test_returns_only_own_cards(self, active_client, active_user):
        CreditCardFactory(user=active_user)
        CreditCardFactory()  # other user

        res = active_client.get(CARDS_URL)
        assert res.status_code == status.HTTP_200_OK
        assert len(res.data) == 1

    def test_inactive_subscription_returns_403(self, inactive_client):
        res = inactive_client.get(CARDS_URL)
        assert res.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
class TestCreditCardCreate:
    def test_creates_card_scoped_to_user(self, active_client, active_user):
        payload = {
            "name": "Visa Gold",
            "last_four_digits": "4567",
            "credit_limit": "10000.00",
            "closing_day": 15,
            "due_day": 22,
            "color": "#FF5722",
        }
        res = active_client.post(CARDS_URL, payload)
        assert res.status_code == status.HTTP_201_CREATED
        assert CreditCard.objects.filter(user=active_user, name="Visa Gold").exists()

    def test_missing_required_fields_returns_400(self, active_client):
        res = active_client.post(CARDS_URL, {"name": "Incomplete"})
        assert res.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
class TestCreditCardDetail:
    def test_retrieve_own_card(self, active_client, active_user):
        card = CreditCardFactory(user=active_user)
        res = active_client.get(card_detail(card.pk))
        assert res.status_code == status.HTTP_200_OK
        assert res.data["name"] == card.name

    def test_other_users_card_returns_404(self, active_client):
        other_card = CreditCardFactory()
        res = active_client.get(card_detail(other_card.pk))
        assert res.status_code == status.HTTP_404_NOT_FOUND

    def test_update_card(self, active_client, active_user):
        card = CreditCardFactory(user=active_user)
        res = active_client.patch(card_detail(card.pk), {"name": "Platinum"})
        assert res.status_code == status.HTTP_200_OK
        card.refresh_from_db()
        assert card.name == "Platinum"

    def test_delete_card(self, active_client, active_user):
        card = CreditCardFactory(user=active_user)
        res = active_client.delete(card_detail(card.pk))
        assert res.status_code == status.HTTP_204_NO_CONTENT
        assert not CreditCard.objects.filter(pk=card.pk).exists()

    def test_cannot_delete_other_users_card(self, active_client):
        other = CreditCardFactory()
        res = active_client.delete(card_detail(other.pk))
        assert res.status_code == status.HTTP_404_NOT_FOUND
