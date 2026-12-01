"""Which articles an editor is responsible for."""

from .models import Article


def editor_articles(user):
    """Articles from the publisher this editor works for."""
    if user.editor_publisher_id is None:
        return Article.objects.none()
    return Article.objects.filter(publisher_id=user.editor_publisher_id)
