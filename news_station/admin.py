"""Admin configuration for news_station."""

from django.contrib import admin

from .models import Article, Newsletter, Publisher


@admin.register(Publisher)
class PublisherAdmin(admin.ModelAdmin):
    """Admin list and journalist picker for publishers."""

    list_display = ("name", "created_at")
    filter_horizontal = ("journalists",)


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    """Admin list, filters and search for articles."""

    list_display = ("title", "author", "publisher", "approved", "created_at")
    list_filter = ("approved", "publisher")
    search_fields = ("title", "content")


@admin.register(Newsletter)
class NewsletterAdmin(admin.ModelAdmin):
    """Admin list and article picker for newsletters."""

    list_display = ("title", "author", "created_at")
    filter_horizontal = ("articles",)
