"""Custom object-level permissions for strict user data isolation."""

from rest_framework import permissions


class IsOwner(permissions.BasePermission):
    """Allow access only to objects owned by the authenticated user."""

    def has_object_permission(self, request, view, obj):
        if hasattr(obj, 'user_id'):
            return obj.user_id == request.user.id
        return obj.id == request.user.id
