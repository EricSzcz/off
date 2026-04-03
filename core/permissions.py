from rest_framework.permissions import BasePermission


class HasActiveSubscription(BasePermission):
    """
    Allows access only to users with an active or trialing subscription.
    """
    message = "An active subscription is required to access this resource."

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        sub = getattr(request.user, "subscription", None)
        return sub is not None and sub.is_active
