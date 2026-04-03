from django.db.models import Q
from rest_framework import mixins, status
from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet

from core.permissions import HasActiveSubscription

from .models import Category
from .serializers import CategorySerializer


class CategoryViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    GenericViewSet,
):
    serializer_class = CategorySerializer
    permission_classes = [HasActiveSubscription]

    def get_queryset(self):
        """Return system categories + the current user's own categories."""
        return Category.objects.filter(
            Q(is_system=True) | Q(user=self.request.user)
        )

    def perform_create(self, serializer):
        serializer.save(user=self.request.user, is_system=False)

    def _is_own_category(self, instance):
        return instance.user == self.request.user and not instance.is_system

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        if not self._is_own_category(instance):
            return Response(
                {"detail": "System categories cannot be modified."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if not self._is_own_category(instance):
            return Response(
                {"detail": "System categories cannot be deleted."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().destroy(request, *args, **kwargs)
