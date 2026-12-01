"""
news_station/views.py
The article list and article detail pages.
"""

from functools import wraps

from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth import get_user_model
from django.contrib import messages
from django.views.decorators.http import require_POST

# from django.core.exceptions import ValidationError
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, render, redirect

from .access import editor_articles, subscribed_articles
from .models import Article, Publisher, Newsletter
from .forms import ArticleForm, NewsletterForm


def home(request):
    """Show a page of approved articles, newest first."""
    approved = Article.objects.filter(approved=True).select_related(
        "author", "publisher"
    )
    page_obj = Paginator(approved, 10).get_page(request.GET.get("page"))
    return render(
        request,
        "news_station/home.html",
        {"articles": page_obj, "page_obj": page_obj},
    )


def get_manageable_article(user, pk):
    """Editors reach their publishers' articles; journalists their own."""
    if user.is_editor:
        return get_object_or_404(editor_articles(user), pk=pk)
    return get_object_or_404(Article, pk=pk, author=user)


# ***** ARTICLE VIEWS - START *****
@login_required
@permission_required("news_station.add_article", raise_exception=True)
def my_articles(request):
    """
    List the logged-in journalist's articles.
    """

    articles = request.user.articles.select_related("publisher")
    return render(
        request, "news_station/my_articles.html", {"articles": articles}
    )


@login_required
@permission_required("news_station.add_article", raise_exception=True)
def create_article(request):
    """Create an article owned by the logged-in journalist."""

    if request.method == "POST":
        form = ArticleForm(request.POST, user=request.user)
        if form.is_valid():
            article = form.save()
            messages.success(
                request,
                (
                    "Article published."
                    if article.approved
                    else "Article submitted for approval."
                ),
            )
            return redirect("article_detail", pk=article.pk)
    else:
        form = ArticleForm(user=request.user)

    return render(request, "news_station/create_article.html", {"form": form})


@login_required
@permission_required("news_station.change_article", raise_exception=True)
def edit_article(request, pk):
    """
    Edit an article's title, content or publisher.

    Journalists can edit their own articles; editors can edit any article
    """

    article = get_manageable_article(request.user, pk)

    if request.method == "POST":
        form = ArticleForm(request.POST, instance=article, user=request.user)
        if form.is_valid():
            article = form.save(commit=False)
            if not request.user.is_editor:
                article.approved = False
                article.approved_by = None
            article.save()
            messages.success(request, "Article updated.")
            return redirect("article_detail", pk=article.pk)
    else:
        form = ArticleForm(instance=article, user=request.user)

    return render(
        request,
        "news_station/edit_article.html",
        {"form": form, "article": article},
    )


@login_required
@permission_required("news_station.delete_article", raise_exception=True)
@require_POST
def delete_article(request, pk):
    """
    Delete an article (POST only).
    """

    article = get_manageable_article(request.user, pk)

    article.delete()
    messages.success(request, "Article deleted.")
    return redirect("home")


def article_detail(request, pk):
    """
    Show one article.

    Unapproved articles are only visible to their author and to the
    editors of the article's publisher; everyone else gets a 404.
    """
    article = get_object_or_404(
        Article.objects.select_related("author", "publisher"), pk=pk
    )
    user = request.user
    is_publisher_editor = (
        user.is_authenticated
        and user.is_editor
        and article.publisher_id is not None
        and article.publisher_id == user.editor_publisher_id
    )
    can_manage = user == article.author or is_publisher_editor
    if not article.approved and not can_manage:
        raise Http404("Article not found.")

    return render(
        request,
        "news_station/article_detail.html",
        {
            "article": article,
            "can_manage": can_manage,
            "is_publisher_editor": is_publisher_editor,
        },
    )


def publisher_detail(request, pk):
    """Show a publisher and its approved articles, with a subscribe button."""
    publisher = get_object_or_404(Publisher, pk=pk)
    articles = publisher.articles.filter(approved=True).select_related(
        "author"
    )
    is_subscribed = (
        request.user.is_authenticated
        and request.user.is_reader
        and request.user.subscribed_publishers.filter(pk=pk).exists()
    )
    return render(
        request,
        "news_station/publisher_detail.html",
        {
            "publisher": publisher,
            "articles": articles,
            "is_subscribed": is_subscribed,
        },
    )


def journalist_detail(request, pk):
    """
    Show a journalist and their approved articles, with a subscribe button.
    """

    journalist = get_object_or_404(get_user_model(), pk=pk, role="journalist")
    articles = journalist.articles.filter(approved=True).select_related(
        "publisher"
    )
    is_subscribed = (
        request.user.is_authenticated
        and request.user.is_reader
        and request.user.subscribed_journalists.filter(pk=pk).exists()
    )
    return render(
        request,
        "news_station/journalist_detail.html",
        {
            "journalist": journalist,
            "articles": articles,
            "is_subscribed": is_subscribed,
        },
    )


def set_subscription(request, field, target, subscribe):
    """Add or remove a target from one of the reader's subscription fields."""
    if not request.user.is_reader:
        raise PermissionDenied("Only readers can subscribe.")
    relation = getattr(request.user, field)
    if subscribe:
        relation.add(target)
    else:
        relation.remove(target)


@login_required
@require_POST
def subscribe_publisher(request, pk):
    """Subscribes a Reader to a Publisher"""
    publisher = get_object_or_404(Publisher, pk=pk)
    set_subscription(request, "subscribed_publishers", publisher, True)
    messages.success(request, f"You are now subscribed to {publisher.name}.")
    return redirect("publisher_detail", pk=pk)


@login_required
@require_POST
def unsubscribe_publisher(request, pk):
    """Unsubscribes a Reader from a Publisher"""
    publisher = get_object_or_404(Publisher, pk=pk)
    set_subscription(request, "subscribed_publishers", publisher, False)
    messages.success(request, f"You have unsubscribed from {publisher.name}.")
    return redirect("publisher_detail", pk=pk)


@login_required
@require_POST
def subscribe_journalist(request, pk):
    """Subscribes a Reader to a Journalist"""
    journalist = get_object_or_404(get_user_model(), pk=pk, role="journalist")
    set_subscription(request, "subscribed_journalists", journalist, True)
    messages.success(request, f"You are now following {journalist.username}.")
    return redirect("journalist_detail", pk=pk)


@login_required
@require_POST
def unsubscribe_journalist(request, pk):
    """Unsubscribes a Reader from a Journalist"""
    journalist = get_object_or_404(get_user_model(), pk=pk, role="journalist")
    set_subscription(request, "subscribed_journalists", journalist, False)
    messages.success(request, f"You have unfollowed {journalist.username}.")
    return redirect("journalist_detail", pk=pk)


def editor_required(view):
    """Allow only users with the Editor role (403 for everyone else)."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_editor:
            raise PermissionDenied("Editors only.")
        return view(request, *args, **kwargs)

    return wrapper


@login_required
@editor_required
def review_queue(request):
    """List unapproved articles, oldest first."""
    articles = (
        editor_articles(request.user)
        .filter(approved=False)
        .select_related("author", "publisher")
        .order_by("created_at")
    )
    return render(
        request, "news_station/review_queue.html", {"articles": articles}
    )


@login_required
@editor_required
@require_POST
def approve_article(request, pk):
    """Approve an article (POST only). Saving fires the approval signal."""
    article = get_object_or_404(editor_articles(request.user), pk=pk)
    if article.approved:
        messages.info(request, "That article is already approved.")
    else:
        article.approved = True
        article.approved_by = request.user
        article.save()
        messages.success(request, f'"{article.title}" has been approved.')
    return redirect("review_queue")


def get_editable_newsletter(user, pk):
    """Return a newsletter the user may change, or raise a 404."""
    newsletter = get_object_or_404(Newsletter, pk=pk)

    if not can_manage_newsletter(user, newsletter):
        raise Http404

    return newsletter


def newsletter_list(request):
    """List all newsletters, newest first."""
    newsletters = Newsletter.objects.select_related("author", "publisher")
    return render(
        request,
        "news_station/newsletter_list.html",
        {"newsletters": newsletters},
    )


def newsletter_detail(request, pk):
    """Show a newsletter and its approved articles."""
    newsletter = get_object_or_404(
        Newsletter.objects.select_related("author", "publisher"), pk=pk
    )
    articles = newsletter.articles.filter(approved=True).select_related(
        "author", "publisher"
    )
    return render(
        request,
        "news_station/newsletter_detail.html",
        {
            "newsletter": newsletter,
            "articles": articles,
            "can_manage": can_manage_newsletter(request.user, newsletter),
        },
    )


@login_required
@permission_required("news_station.add_newsletter", raise_exception=True)
def create_newsletter(request):
    """Create a newsletter owned by the logged-in journalist or editor."""

    if request.user.is_editor and request.user.editor_publisher_id is None:
        raise PermissionDenied(
            "Ask a publisher to add you as an editor."
        )

    if request.method == "POST":
        form = NewsletterForm(
            request.POST,
            user=request.user,
        )

        if form.is_valid():
            newsletter = form.save()
            messages.success(request, "Newsletter created.")
            return redirect("newsletter_detail", pk=newsletter.pk)
    else:
        form = NewsletterForm(user=request.user)

    return render(
        request,
        "news_station/newsletter_form.html",
        {"form": form, "heading": "New Newsletter"},
    )


@login_required
@permission_required("news_station.add_newsletter", raise_exception=True)
def my_newsletters(request):
    """Display newsletters created by the logged-in user."""

    newsletters = request.user.newsletters.all()

    return render(
        request,
        "news_station/my_newsletters.html",
        {"newsletters": newsletters},
    )


@login_required
@permission_required("news_station.change_newsletter", raise_exception=True)
def edit_newsletter(request, pk):
    """
    Edit a newsletter's title, description or articles.

    Journalists can edit their own newsletters; editors can edit any.
    """

    newsletter = get_editable_newsletter(request.user, pk)

    if request.method == "POST":
        form = NewsletterForm(
            request.POST, instance=newsletter, user=request.user
        )
        if form.is_valid():
            form.save()
            messages.success(request, "Newsletter updated.")
            return redirect("newsletter_detail", pk=newsletter.pk)
    else:
        form = NewsletterForm(instance=newsletter, user=request.user)

    return render(
        request,
        "news_station/newsletter_form.html",
        {
            "form": form,
            "newsletter": newsletter,
            "heading": "Edit Newsletter",
        },
    )


def can_manage_newsletter(user, newsletter):
    """True if the user may edit or delete this newsletter."""
    if not user.is_authenticated:
        return False
    if newsletter.author_id == user.pk:
        return True
    return (
        user.is_editor
        and newsletter.publisher_id is not None
        and newsletter.publisher_id == user.editor_publisher_id
    )


@login_required
@permission_required("news_station.delete_newsletter", raise_exception=True)
@require_POST
def delete_newsletter(request, pk):
    """
    Delete a newsletter (POST only).
    """

    newsletter = get_editable_newsletter(request.user, pk)

    newsletter.delete()
    messages.success(request, "Newsletter deleted.")
    return redirect("newsletter_list")


def publisher_list(request):
    """List all publishers."""
    return render(
        request,
        "news_station/publisher_list.html",
        {"publishers": Publisher.objects.all()},
    )


@login_required
def my_feed(request):
    """Show approved articles from the reader's subscriptions."""
    if not request.user.is_reader:
        raise PermissionDenied("Only readers have a feed.")

    articles = subscribed_articles(request.user)
    page_obj = Paginator(articles, 10).get_page(request.GET.get("page"))
    return render(
        request,
        "news_station/my_feed.html",
        {"articles": page_obj, "page_obj": page_obj},
    )


def publisher_required(view):
    """Allow only users with the Publisher role (403 for everyone else)."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_publisher:
            raise PermissionDenied("Publishers only.")
        return view(request, *args, **kwargs)

    return wrapper


@login_required
@publisher_required
def manage_publisher(request):
    """Show the publisher's staff and a form to add more."""
    publisher = get_object_or_404(Publisher, owner=request.user)
    return render(
        request,
        "news_station/manage_publisher.html",
        {
            "publisher": publisher,
            "editors": publisher.editors.all(),
            "journalists": publisher.journalists.all(),
        },
    )


@login_required
@publisher_required
@require_POST
def add_staff(request):
    """Add an existing editor or journalist account to this publisher."""
    publisher = get_object_or_404(Publisher, owner=request.user)
    username = request.POST.get("username", "").strip()
    role = request.POST.get("role")

    if role not in ("editor", "journalist"):
        messages.error(request, "Choose Editor or Journalist.")
        return redirect("manage_publisher")

    person = (
        get_user_model()
        .objects.filter(username__iexact=username, role=role)
        .first()
    )
    if person is None:
        messages.error(request, f'No {role} account called "{username}".')
    elif role == "editor":
        if person.editor_publisher_id not in (None, publisher.pk):
            messages.error(
                request, f"{person.username} already works for a publisher."
            )
        else:
            person.editor_publisher = publisher
            person.save()
            messages.success(request, f"{person.username} added as editor.")
    else:
        publisher.journalists.add(person)
        messages.success(request, f"{person.username} added as journalist.")
    return redirect("manage_publisher")


@login_required
@publisher_required
@require_POST
def remove_staff(request, pk):
    """Remove an editor or journalist from this publisher."""
    publisher = get_object_or_404(Publisher, owner=request.user)

    editor = publisher.editors.filter(pk=pk).first()
    journalist = publisher.journalists.filter(pk=pk).first()
    if editor:
        editor.editor_publisher = None
        editor.save()
        messages.success(request, f"{editor.username} removed.")
    elif journalist:
        publisher.journalists.remove(journalist)
        messages.success(request, f"{journalist.username} removed.")
    else:
        raise Http404("That person does not work for this publisher.")
    return redirect("manage_publisher")
