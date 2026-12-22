"""App configuration for news_station."""

from django.apps import AppConfig


class NewsStationConfig(AppConfig):
    """Configure news_station and connecgt its signals."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "news_station"

    def ready(self):
        """Import signals so approval emails are sent."""
        from . import signals  # noqa: F401
