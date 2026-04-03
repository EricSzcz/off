import pytest
from rest_framework import status

from tests.factories import UserFactory


REGISTER_URL = "/auth/register/"
LOGIN_URL = "/auth/login/"
REFRESH_URL = "/auth/refresh/"
LOGOUT_URL = "/auth/logout/"
ME_URL = "/auth/me/"


# ── Register ──────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestRegister:
    def test_valid_registration_returns_tokens(self, api_client):
        payload = {"email": "new@example.com", "password": "strongpass1"}
        res = api_client.post(REGISTER_URL, payload)
        assert res.status_code == status.HTTP_201_CREATED
        assert "access" in res.data
        assert "refresh" in res.data
        assert res.data["user"]["email"] == "new@example.com"

    def test_duplicate_email_returns_400(self, api_client, db):
        UserFactory(email="taken@example.com")
        payload = {"email": "taken@example.com", "password": "strongpass1"}
        res = api_client.post(REGISTER_URL, payload)
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_missing_email_returns_400(self, api_client):
        res = api_client.post(REGISTER_URL, {"password": "strongpass1"})
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_missing_password_returns_400(self, api_client):
        res = api_client.post(REGISTER_URL, {"email": "a@b.com"})
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_short_password_returns_400(self, api_client):
        res = api_client.post(REGISTER_URL, {"email": "a@b.com", "password": "short"})
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_default_currency_is_brl(self, api_client):
        res = api_client.post(REGISTER_URL, {"email": "c@d.com", "password": "pass12345"})
        assert res.data["user"]["currency"] == "BRL"

    def test_default_timezone(self, api_client):
        res = api_client.post(REGISTER_URL, {"email": "e@f.com", "password": "pass12345"})
        assert res.data["user"]["timezone"] == "America/Sao_Paulo"


# ── Login ─────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestLogin:
    def test_valid_credentials_returns_tokens(self, api_client, db):
        UserFactory(email="login@example.com")
        res = api_client.post(LOGIN_URL, {"email": "login@example.com", "password": "password123"})
        assert res.status_code == status.HTTP_200_OK
        assert "access" in res.data
        assert "refresh" in res.data

    def test_wrong_password_returns_400(self, api_client, db):
        UserFactory(email="bad@example.com")
        res = api_client.post(LOGIN_URL, {"email": "bad@example.com", "password": "wrongpass"})
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_nonexistent_user_returns_400(self, api_client):
        res = api_client.post(LOGIN_URL, {"email": "ghost@example.com", "password": "password123"})
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_missing_fields_returns_400(self, api_client):
        res = api_client.post(LOGIN_URL, {"email": "a@b.com"})
        assert res.status_code == status.HTTP_400_BAD_REQUEST


# ── Refresh ───────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestRefresh:
    def _get_refresh_token(self, api_client):
        UserFactory(email="refresh@example.com")
        res = api_client.post(LOGIN_URL, {"email": "refresh@example.com", "password": "password123"})
        return res.data["refresh"]

    def test_valid_refresh_token_returns_new_access(self, api_client):
        refresh = self._get_refresh_token(api_client)
        res = api_client.post(REFRESH_URL, {"refresh": refresh})
        assert res.status_code == status.HTTP_200_OK
        assert "access" in res.data

    def test_invalid_refresh_token_returns_401(self, api_client):
        res = api_client.post(REFRESH_URL, {"refresh": "not-a-real-token"})
        assert res.status_code == status.HTTP_401_UNAUTHORIZED

    def test_missing_refresh_token_returns_400(self, api_client):
        res = api_client.post(REFRESH_URL, {})
        assert res.status_code == status.HTTP_400_BAD_REQUEST


# ── Me ────────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestMe:
    def test_get_returns_current_user(self, auth_client, user):
        res = auth_client.get(ME_URL)
        assert res.status_code == status.HTTP_200_OK
        assert res.data["email"] == user.email

    def test_patch_updates_phone(self, auth_client):
        res = auth_client.patch(ME_URL, {"phone": "+5511999999999"})
        assert res.status_code == status.HTTP_200_OK
        assert res.data["phone"] == "+5511999999999"

    def test_patch_updates_currency(self, auth_client):
        res = auth_client.patch(ME_URL, {"currency": "USD"})
        assert res.status_code == status.HTTP_200_OK
        assert res.data["currency"] == "USD"

    def test_unauthenticated_returns_401(self, api_client):
        res = api_client.get(ME_URL)
        assert res.status_code == status.HTTP_401_UNAUTHORIZED

    def test_cannot_change_email_via_patch(self, auth_client, user):
        res = auth_client.patch(ME_URL, {"email": "hacker@example.com"})
        assert res.status_code == status.HTTP_200_OK
        assert res.data["email"] == user.email  # unchanged


# ── Logout ────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestLogout:
    def test_logout_blacklists_refresh_token(self, api_client, db):
        UserFactory(email="logout@example.com")
        login_res = api_client.post(LOGIN_URL, {"email": "logout@example.com", "password": "password123"})
        refresh = login_res.data["refresh"]
        access = login_res.data["access"]

        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        res = api_client.post(LOGOUT_URL, {"refresh": refresh})
        assert res.status_code == status.HTTP_204_NO_CONTENT

        # Token is now blacklisted — refresh should fail
        res2 = api_client.post(REFRESH_URL, {"refresh": refresh})
        assert res2.status_code == status.HTTP_401_UNAUTHORIZED

    def test_logout_requires_auth(self, api_client):
        res = api_client.post(LOGOUT_URL, {"refresh": "any"})
        assert res.status_code == status.HTTP_401_UNAUTHORIZED
