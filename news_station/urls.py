"""
URL routes for news_station.
"""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("articles/<int:pk>/", views.article_detail, name="article_detail"),
    path("articles/new/", views.create_article, name="create_article"),
    path("articles/<int:pk>/edit/", views.edit_article, name="edit_article"),
    path(
        "articles/<int:pk>/delete/",
        views.delete_article,
        name="delete_article",
    ),
    path("my_articles/", views.my_articles, name="my_articles"),
    path("publishers/", views.publisher_list, name="publisher_list"),
    path(
        "publishers/<int:pk>/",
        views.publisher_detail,
        name="publisher_detail",
    ),
    path(
        "publishers/<int:pk>/subscribe/",
        views.subscribe_publisher,
        name="subscribe_publisher",
    ),
    path(
        "publishers/<int:pk>/unsubscribe/",
        views.unsubscribe_publisher,
        name="unsubscribe_publisher",
    ),
    path(
        "journalists/<int:pk>/",
        views.journalist_detail,
        name="journalist_detail",
    ),
    path(
        "journalists/<int:pk>/subscribe/",
        views.subscribe_journalist,
        name="subscribe_journalist",
    ),
    path(
        "journalists/<int:pk>/unsubscribe/",
        views.unsubscribe_journalist,
        name="unsubscribe_journalist",
    ),
    path("review/", views.review_queue, name="review_queue"),
    path(
        "articles/<int:pk>/approve/",
        views.approve_article,
        name="approve_article",
    ),
    path("newsletters/", views.newsletter_list, name="newsletter_list"),
    path(
        "newsletters/new/", views.create_newsletter, name="create_newsletter"
    ),
    path("newsletters/mine/", views.my_newsletters, name="my_newsletters"),
    path(
        "newsletters/<int:pk>/",
        views.newsletter_detail,
        name="newsletter_detail",
    ),
    path(
        "newsletters/<int:pk>/edit/",
        views.edit_newsletter,
        name="edit_newsletter",
    ),
    path(
        "newsletters/<int:pk>/delete/",
        views.delete_newsletter,
        name="delete_newsletter",
    ),
    path("feed/", views.my_feed, name="my_feed"),
    path("publisher/manage/", views.manage_publisher, name="manage_publisher"),
    path("publisher/staff/add/", views.add_staff, name="add_staff"),
    path(
        "publisher/staff/<int:pk>/remove/",
        views.remove_staff,
        name="remove_staff",
    ),
]
