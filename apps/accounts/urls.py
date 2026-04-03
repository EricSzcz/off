from rest_framework.routers import DefaultRouter

from .views import AccountViewSet, CreditCardViewSet

router = DefaultRouter()
router.register("accounts", AccountViewSet, basename="account")
router.register("credit-cards", CreditCardViewSet, basename="credit-card")

urlpatterns = router.urls
