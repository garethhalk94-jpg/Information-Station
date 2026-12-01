"""API routes, included at /api/."""

from django.urls import path
from rest_framework.authtoken.views import obtain_auth_token

from . import api_views

urlpatterns = [
    path("token/", obtain_auth_token, name="api_token"),
    path(
        "articles/",
        api_views.ArticleListCreateView.as_view(),
        name="api_article_list",
    ),
    path(
        "articles/subscribed/",
        api_views.SubscribedArticlesView.as_view(),
        name="api_article_subscribed",
    ),
    path(
        "articles/<int:pk>/",
        api_views.ArticleDetailView.as_view(),
        name="api_article_detail",
    ),
    path(
        "approved/",
        api_views.ApprovedArticleLogView.as_view(),
        name="api_approved",
    ),
    path(
        "newsletters/",
        api_views.NewsletterListView.as_view(),
        name="api_newsletter_list",
    ),
    path(
        "publishers/",
        api_views.PublisherListViews.as_view(),
        name="api_publisher_list",
    ),
]
