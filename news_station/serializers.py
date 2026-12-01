"""DRF serializers for the news API."""

from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Article, Newsletter, Publisher

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """Public user details (never the password)."""

    class Meta:
        model = User
        fields = ["id", "username", "role"]


class PublisherSerializer(serializers.ModelSerializer):
    editors = UserSerializer(many=True, read_only=True)
    journalists = UserSerializer(many=True, read_only=True)

    class Meta:
        model = Publisher
        fields = ["id", "name", "description", "editors", "journalists"]


class ArticleSerializer(serializers.ModelSerializer):
    author = serializers.ReadOnlyField(source="author.username")
    approved_by = serializers.ReadOnlyField(
        source="approved_by.username", default=None
    )
    publisher = serializers.PrimaryKeyRelatedField(
        queryset=Publisher.objects.all(), required=False, allow_null=True
    )

    class Meta:
        model = Article
        fields = [
            "id",
            "title",
            "content",
            "author",
            "publisher",
            "created_at",
            "approved",
            "approved_by",
        ]
        read_only_fields = ["id", "created_at", "approved_by"]

    def validate_approved(self, value):
        """Only editors may approve."""
        if value and not self.context["request"].user.is_editor:
            raise serializers.ValidationError(
                "Only editors can approve articles."
            )
        return value

    def validate(self, attrs):
        """The author must write for the chosen publisher (as in clean())."""
        author = (
            self.instance.author
            if self.instance
            else self.context["request"].user
        )
        publisher = attrs.get(
            "publisher", getattr(self.instance, "publisher", None)
        )
        if (
            publisher
            and not publisher.journalists.filter(pk=author.pk).exists()
        ):
            raise serializers.ValidationError(
                {
                    "publisher": (
                        "The author is not a journalist at this publisher."
                    )
                }
            )
        return attrs


class NewsletterSerializer(serializers.ModelSerializer):
    author = serializers.ReadOnlyField(source="author.name")
    created_by = serializers.ReadOnlyField(source="created_by.username")

    articles = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Article.objects.filter(approved=True),
        required=False,
    )

    class Meta:
        model = Newsletter
        fields = [
            "id",
            "title",
            "description",
            "created_at",
            "author",
            "created_by",
            "articles",
        ]
        read_only_fields = [
            "id",
            "created_at",
            "author",
            "created_by",
        ]
