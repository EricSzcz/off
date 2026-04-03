import pytest
from rest_framework import status

from apps.categories.models import Category
from tests.factories import CategoryFactory, SystemCategoryFactory, UserFactory

CATEGORIES_URL = "/categories/"


def category_detail(pk):
    return f"/categories/{pk}/"


@pytest.fixture
def active_user(db):
    return UserFactory()


@pytest.fixture
def active_client(active_user):
    from rest_framework.test import APIClient
    client = APIClient()
    client.force_authenticate(user=active_user)
    return client


# ── List ──────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestCategoryList:
    def test_returns_system_and_own_categories(self, active_client, active_user):
        sys_cat = SystemCategoryFactory()
        own_cat = CategoryFactory(user=active_user)
        CategoryFactory()  # another user's category — should NOT appear

        res = active_client.get(CATEGORIES_URL)
        assert res.status_code == status.HTTP_200_OK
        ids = [c["id"] for c in res.data]
        assert sys_cat.pk in ids
        assert own_cat.pk in ids
        assert len([c for c in res.data if not c["is_system"]]) == 1

    def test_does_not_return_other_users_custom_categories(self, active_client, active_user):
        other_cat = CategoryFactory()  # different user
        res = active_client.get(CATEGORIES_URL)
        ids = [c["id"] for c in res.data]
        assert other_cat.pk not in ids

    def test_unauthenticated_returns_401(self, api_client):
        res = api_client.get(CATEGORIES_URL)
        assert res.status_code == status.HTTP_401_UNAUTHORIZED


# ── Create ────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestCategoryCreate:
    def test_creates_custom_category_for_user(self, active_client, active_user):
        payload = {"name": "Pets", "type": "expense", "color": "#FF5722"}
        res = active_client.post(CATEGORIES_URL, payload)
        assert res.status_code == status.HTTP_201_CREATED
        assert res.data["is_system"] is False
        assert Category.objects.filter(user=active_user, name="Pets").exists()

    def test_is_system_flag_cannot_be_set_by_user(self, active_client):
        payload = {"name": "Hacked System", "type": "expense", "is_system": True}
        res = active_client.post(CATEGORIES_URL, payload)
        assert res.status_code == status.HTTP_201_CREATED
        assert res.data["is_system"] is False  # forced to False by view

    def test_missing_type_returns_400(self, active_client):
        res = active_client.post(CATEGORIES_URL, {"name": "No Type"})
        assert res.status_code == status.HTTP_400_BAD_REQUEST

    def test_invalid_type_returns_400(self, active_client):
        res = active_client.post(CATEGORIES_URL, {"name": "Bad", "type": "invalid"})
        assert res.status_code == status.HTTP_400_BAD_REQUEST


# ── Update ────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestCategoryUpdate:
    def test_can_update_own_category(self, active_client, active_user):
        cat = CategoryFactory(user=active_user)
        res = active_client.patch(category_detail(cat.pk), {"name": "Updated"})
        assert res.status_code == status.HTTP_200_OK
        cat.refresh_from_db()
        assert cat.name == "Updated"

    def test_cannot_update_system_category(self, active_client):
        sys_cat = SystemCategoryFactory()
        res = active_client.patch(category_detail(sys_cat.pk), {"name": "Hacked"})
        assert res.status_code == status.HTTP_403_FORBIDDEN

    def test_cannot_update_other_users_category(self, active_client):
        other_cat = CategoryFactory()
        res = active_client.patch(category_detail(other_cat.pk), {"name": "Hacked"})
        assert res.status_code == status.HTTP_404_NOT_FOUND


# ── Delete ────────────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestCategoryDelete:
    def test_can_delete_own_category(self, active_client, active_user):
        cat = CategoryFactory(user=active_user)
        res = active_client.delete(category_detail(cat.pk))
        assert res.status_code == status.HTTP_204_NO_CONTENT
        assert not Category.objects.filter(pk=cat.pk).exists()

    def test_cannot_delete_system_category(self, active_client):
        sys_cat = SystemCategoryFactory()
        res = active_client.delete(category_detail(sys_cat.pk))
        assert res.status_code == status.HTTP_403_FORBIDDEN
        assert Category.objects.filter(pk=sys_cat.pk).exists()

    def test_cannot_delete_other_users_category(self, active_client):
        other = CategoryFactory()
        res = active_client.delete(category_detail(other.pk))
        assert res.status_code == status.HTTP_404_NOT_FOUND
