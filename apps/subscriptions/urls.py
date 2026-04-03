from rest_framework.routers import DefaultRouter

from .views import StripeWebhookViewSet

router = DefaultRouter()
router.register("", StripeWebhookViewSet, basename="webhooks")

urlpatterns = router.urls
