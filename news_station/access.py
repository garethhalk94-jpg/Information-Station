"""Which articles an editor is responsible for."""

from .models import Article


def editor_articles(user):
    """Articles from the publishers this editor works for."""
    return Article.objects.filter(publisher__in=user.publishers_edited.all())
