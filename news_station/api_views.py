"""API views for articles and the approved-article log."""

import logging
from secrets import compare_digest

from django.conf import settings
from django.db.models import Q
from rest_framework import generics, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Article
from .permissions import ArticlePermission, IsReader
from .serializers import ArticleSerializer

logger = logging.getLogger(__name__)


class ArticleListCreateView(generics.ListCreateAPIView):
    """GET: all approved articles. POST: journalists create an article."""

    serializer_class = ArticleSerializer
    permission_classes = [ArticlePermission]

    def get_queryset(self):
        return Article.objects.filter(approved=True).select_related(
            "author", "publisher"
        )

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)


class SubscribedArticlesView(generics.ListAPIView):
    """GET: approved articles from the reader's subscriptions."""

    serializer_class = ArticleSerializer
    permission_classes = [IsReader]

    def get_queryset(self):
        user = self.request.user
        return (
            Article.objects.filter(approved=True)
            .filter(
                Q(author__in=user.subscribed_journalists.all())
                | Q(publisher__in=user.subscribed_publishers.all())
            )
            .select_related("author", "publisher")
        )


class ArticleDetailView(generics.RetrieveUpdateDestroyAPIView):
    """GET, PUT/PATCH and DELETE for one article."""

    serializer_class = ArticleSerializer
    permission_classes = [ArticlePermission]

    def get_queryset(self):
        articles = Article.objects.select_related("author", "publisher")
        user = self.request.user
        visible = Q(approved=True) | Q(author=user)
        if user.is_editor:
            visible |= Q(publisher__in=user.publishers_edited.all())
        return articles.filter(visible)

    def perform_update(self, serializer):
        user = self.request.user
        if user.is_editor:
            extra = {}
            if "approved" in serializer.validated_data:
                approved = serializer.validated_data["approved"]
                extra["approved_by"] = user if approved else None
            serializer.save(**extra)
        else:
            # A journalist's edit sends the article back for approval.
            serializer.save(approved=False, approved_by=None)


class ApprovedArticleLogView(APIView):
    """Receive the POST sent by the approval signal and log it."""

    authentication_classes = []  # the signal has no user token
    permission_classes = [AllowAny]

    def post(self, request):
        sent = request.headers.get("X-API-Key", "")
        expected = getattr(settings, "APPROVED_API_KEY", "")
        if not expected or not compare_digest(
            sent.encode(), expected.encode()
        ):
            return Response(
                {"detail": "Invalid API key."},
                status=status.HTTP_403_FORBIDDEN,
            )
        logger.info("Approved article logged: %s", request.data)
        return Response({"status": "logged"}, status=status.HTTP_201_CREATED)
