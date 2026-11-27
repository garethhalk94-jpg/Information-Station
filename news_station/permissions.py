"""Role-based permissions for the API."""

from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsReader(BasePermission):
    """Readers only."""

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_reader


class ArticlePermission(BasePermission):
    """Readers read; journalists create; journalists and editors change."""

    def has_permission(self, request, view):
        user = request.user
        if not user.is_authenticated:
            return False
        if request.method in SAFE_METHODS:
            return True
        if request.method == "POST":
            return user.is_journalist
        return user.is_journalist or user.is_editor  # PUT, PATCH, DELETE

    def has_object_permission(self, request, view, obj):
        if request.user.is_editor:
            return True
        return obj.author == request.user
