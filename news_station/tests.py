from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from news_station.forms import NewsletterForm
from news_station.models import Article, Newsletter, Publisher
from user_station.models import CustomUser


class NoNetworkTestCase(TestCase):
    """TestCase that blocks the approval signal's real HTTP call."""

    def setUp(self):
        super().setUp()
        patcher = patch("news_station.signals.requests.post")
        self.mock_post = patcher.start()
        self.addCleanup(patcher.stop)


def make_user(username, role):
    return CustomUser.objects.create_user(
        username, f"{username}@example.com", "Pass12345!x", role=role
    )


class CreateArticleTests(NoNetworkTestCase):
    def setUp(self):
        super().setUp()
        self.journalist = CustomUser.objects.create_user(
            "jane", "jane@example.com", "Pass12345!", role="journalist"
        )
        self.reader = CustomUser.objects.create_user(
            "rob", "rob@example.com", "Pass12345!", role="reader"
        )
        self.url = reverse("create_article")

    def test_journalist_can_create_article(self):
        self.client.force_login(self.journalist)

        self.publisher = Publisher.objects.create(name="Daily Planet")
        self.publisher.journalists.add(self.journalist)

        response = self.client.post(
            self.url,
            {
                "title": "Hello",
                "content": "Body",
                "publisher": self.publisher.pk,
            },
        )
        article = Article.objects.get(title="Hello")
        self.assertRedirects(
            response, reverse("article_detail", args=[article.pk])
        )
        self.assertEqual(article.author, self.journalist)
        self.assertFalse(article.approved)

    def test_independent_article_is_published_immediately(self):
        self.client.force_login(self.journalist)
        self.client.post(
            self.url, {"title": "Solo", "content": "Body", "publisher": ""}
        )
        self.assertTrue(Article.objects.get(title="Solo").approved)

    def test_reader_cannot_create_article(self):
        self.client.force_login(self.reader)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 403)


class EditDeleteArticleTests(NoNetworkTestCase):
    def setUp(self):
        super().setUp()
        self.owner = CustomUser.objects.create_user(
            "jane", "jane@example.com", "Pass12345!", role="journalist"
        )
        self.other = CustomUser.objects.create_user(
            "john", "john@example.com", "Pass12345!", role="journalist"
        )
        self.reader = CustomUser.objects.create_user(
            "reader", "reader@example.com", "Pass12345!", role="reader"
        )
        self.article = Article.objects.create(
            title="Original", content="Body", author=self.owner
        )

    def check_article_exists(self):
        self.assertTrue(Article.objects.filter(pk=self.article.pk).exists())

    def test_other_journalist_cannot_edit(self):
        self.client.force_login(self.other)
        response = self.client.post(
            reverse("edit_article", args=[self.article.pk]),
            {"title": "Edit", "content": "Body", "publisher": ""},
        )
        self.assertEqual(response.status_code, 404)
        self.article.refresh_from_db()
        self.assertEqual(self.article.title, "Original")

    def test_other_journalist_cannot_delete(self):
        self.client.force_login(self.other)
        response = self.client.post(
            reverse("delete_article", args=[self.article.pk])
        )
        self.assertEqual(response.status_code, 404)
        self.check_article_exists()

    def test_reader_cannot_edit(self):
        self.client.force_login(self.reader)
        response = self.client.post(
            reverse("edit_article", args=[self.article.pk])
        )
        self.assertEqual(response.status_code, 403)

    def test_reader_cannot_delete(self):
        self.client.force_login(self.reader)
        response = self.client.post(
            reverse("delete_article", args=[self.article.pk])
        )
        self.assertEqual(response.status_code, 403)

    def test_owner_journalist_can_edit(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("edit_article", args=[self.article.pk]),
            {"title": "Updated", "content": "Body", "publisher": ""},
        )
        self.assertRedirects(
            response, reverse("article_detail", args=[self.article.pk])
        )
        self.article.refresh_from_db()
        self.assertEqual(self.article.title, "Updated")

    def test_owner_journalist_can_delete(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("delete_article", args=[self.article.pk])
        )
        self.assertRedirects(response, reverse("home"))
        self.assertFalse(Article.objects.filter(pk=self.article.pk).exists())

    def test_delete_requires_post(self):
        self.client.force_login(self.owner)
        response = self.client.get(
            reverse("delete_article", args=[self.article.pk])
        )
        self.assertEqual(response.status_code, 405)
        self.check_article_exists()


class NewsletterTests(NoNetworkTestCase):
    def setUp(self):
        super().setUp()
        self.reader = make_user("reader", "reader")
        self.owner = make_user("jane", "journalist")
        self.other = make_user("john", "journalist")
        self.editor = make_user("edith", "editor")

        publisher = Publisher.objects.create(name="Daily Planet")
        publisher.journalists.add(self.owner)
        self.approved = Article.objects.create(
            title="Approved",
            content="Body",
            author=self.owner,
            publisher=publisher,
            approved=True,
        )
        self.pending = Article.objects.create(
            title="Pending",
            content="Body",
            author=self.owner,
            publisher=publisher,
        )

        self.newsletter = Newsletter.objects.create(
            title="Weekly", description="Desc", author=self.owner
        )
        self.newsletter.articles.add(self.approved)

        pk = self.newsletter.pk
        self.list_url = reverse("newsletter_list")
        self.detail_url = reverse("newsletter_detail", args=[pk])
        self.create_url = reverse("create_newsletter")
        self.edit_url = reverse("edit_newsletter", args=[pk])
        self.delete_url = reverse("delete_newsletter", args=[pk])

    def form_data(self, title="Updated"):
        return {
            "title": title,
            "description": "Desc",
            "articles": [self.approved.pk],
        }

    def test_anonymous_can_view_list_and_detail(self):
        self.assertEqual(self.client.get(self.list_url).status_code, 200)
        self.assertEqual(self.client.get(self.detail_url).status_code, 200)

    def test_reader_can_view_list_and_detail(self):
        self.client.force_login(self.reader)
        self.assertEqual(self.client.get(self.list_url).status_code, 200)
        self.assertEqual(self.client.get(self.detail_url).status_code, 200)

    def test_detail_shows_only_approved_articles(self):
        self.newsletter.articles.add(self.pending)

        response = self.client.get(self.detail_url)

        self.assertEqual(list(response.context["articles"]), [self.approved])

    def test_form_only_offers_approved_articles(self):
        offered = NewsletterForm(user=self.owner).fields["articles"].queryset

        self.assertIn(self.approved, offered)
        self.assertNotIn(self.pending, offered)

    def test_reader_cannot_create_newsletter(self):
        self.client.force_login(self.reader)

        get_response = self.client.get(self.create_url)
        post_response = self.client.post(self.create_url, self.form_data())

        self.assertEqual(get_response.status_code, 403)
        self.assertEqual(post_response.status_code, 403)
        self.assertEqual(Newsletter.objects.count(), 1)

    def test_editor_cannot_create_newsletter(self):
        self.client.force_login(self.editor)

        response = self.client.post(self.create_url, self.form_data("Fresh"))

        self.assertEqual(response.status_code, 403)
        self.assertFalse(Newsletter.objects.filter(title="Fresh").exists())

    def test_anonymous_is_redirected_from_create(self):
        response = self.client.get(self.create_url)

        self.assertEqual(response.status_code, 302)

    def test_journalist_can_create_newsletter(self):
        self.client.force_login(self.owner)

        response = self.client.post(self.create_url, self.form_data("Fresh"))

        created = Newsletter.objects.get(title="Fresh")
        self.assertRedirects(
            response, reverse("newsletter_detail", args=[created.pk])
        )
        self.assertEqual(created.author, self.owner)
        self.assertEqual(list(created.articles.all()), [self.approved])

    def test_author_cannot_be_set_from_the_form(self):
        self.client.force_login(self.owner)
        data = self.form_data("Fresh")
        data["author"] = self.other.pk

        self.client.post(self.create_url, data)

        self.assertEqual(
            Newsletter.objects.get(title="Fresh").author, self.owner
        )

    def test_owner_can_edit_newsletter(self):
        self.client.force_login(self.owner)

        response = self.client.post(self.edit_url, self.form_data("Updated"))

        self.assertRedirects(response, self.detail_url)
        self.newsletter.refresh_from_db()
        self.assertEqual(self.newsletter.title, "Updated")

    def test_other_journalist_cannot_edit_newsletter(self):
        self.client.force_login(self.other)

        response = self.client.post(self.edit_url, self.form_data("Hacked"))

        self.assertEqual(response.status_code, 404)
        self.newsletter.refresh_from_db()
        self.assertEqual(self.newsletter.title, "Weekly")

    def test_editor_can_edit_any_newsletter_without_taking_it_over(self):
        self.client.force_login(self.editor)

        response = self.client.post(self.edit_url, self.form_data("Fixed"))

        self.assertRedirects(response, self.detail_url)
        self.newsletter.refresh_from_db()
        self.assertEqual(self.newsletter.title, "Fixed")
        self.assertEqual(self.newsletter.author, self.owner)

    def test_reader_cannot_edit_newsletter(self):
        self.client.force_login(self.reader)

        response = self.client.post(self.edit_url, self.form_data("Hacked"))

        self.assertEqual(response.status_code, 403)
        self.newsletter.refresh_from_db()
        self.assertEqual(self.newsletter.title, "Weekly")

    def test_delete_requires_post(self):
        self.client.force_login(self.owner)

        response = self.client.get(self.delete_url)

        self.assertEqual(response.status_code, 405)
        self.assertTrue(
            Newsletter.objects.filter(pk=self.newsletter.pk).exists()
        )

    def test_owner_can_delete_newsletter(self):
        self.client.force_login(self.owner)

        response = self.client.post(self.delete_url)

        self.assertRedirects(response, self.list_url)
        self.assertFalse(
            Newsletter.objects.filter(pk=self.newsletter.pk).exists()
        )

    def test_other_journalist_cannot_delete_newsletter(self):
        self.client.force_login(self.other)

        response = self.client.post(self.delete_url)

        self.assertEqual(response.status_code, 404)
        self.assertTrue(
            Newsletter.objects.filter(pk=self.newsletter.pk).exists()
        )

    def test_editor_can_delete_any_newsletter(self):
        self.client.force_login(self.editor)

        response = self.client.post(self.delete_url)

        self.assertRedirects(response, self.list_url)
        self.assertFalse(
            Newsletter.objects.filter(pk=self.newsletter.pk).exists()
        )

    def test_reader_cannot_delete_newsletter(self):
        self.client.force_login(self.reader)

        response = self.client.post(self.delete_url)

        self.assertEqual(response.status_code, 403)
        self.assertTrue(
            Newsletter.objects.filter(pk=self.newsletter.pk).exists()
        )

    def test_my_newsletters_lists_only_own(self):
        Newsletter.objects.create(title="Not mine", author=self.other)
        self.client.force_login(self.owner)

        response = self.client.get(reverse("my_newsletters"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(response.context["newsletters"]), [self.newsletter]
        )

    def test_reader_cannot_open_my_newsletters(self):
        self.client.force_login(self.reader)

        response = self.client.get(reverse("my_newsletters"))

        self.assertEqual(response.status_code, 403)
