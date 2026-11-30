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
        return user.is_journalist or user.is_editor

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        if user.is_editor:
            return (
                obj.publisher_id is not None
                and user.publishers_edited.filter(pk=obj.publisher_id).exists()
            )
        return obj.author == user
