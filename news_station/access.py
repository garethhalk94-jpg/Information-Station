"""Which articles an editor is responsible for."""

from django.db.models import Q

from .models import Article


def editor_articles(user):
    """Articles from the publisher this editor works for."""
    if user.editor_publisher_id is None:
        return Article.objects.none()
    return Article.objects.filter(publisher_id=user.editor_publisher_id)


def subscribed_articles(user):
    """
    Approved articles from the journalists and publishers a reader follows
    """
    return (
        Article.objects.filter(approved=True)
        .filter(
            Q(author__in=user.subscribed_journalists.all())
            | Q(publisher__in=user.subscribed_publishers.all())
        )
        .select_related("author", "publisher")
    )
