from rest_framework import permissions


class IsOwnerOrReadOnly(permissions.BasePermission):
    """Anyone who can see the listing may read it; only the listing's owner may change or delete it."""

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.owner_id == request.user.id
