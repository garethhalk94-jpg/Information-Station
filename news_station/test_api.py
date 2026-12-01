"""API tests for news_station."""

from unittest.mock import patch

import requests
from django.test import override_settings
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from news_station.models import Article, Newsletter, Publisher
from user_station.models import CustomUser


def make_user(username, role):
    return CustomUser.objects.create_user(
        username, f"{username}@example.com", "Pass12345!x", role=role
    )


class ApiTestBase(APITestCase):

    def setUp(self):

        patcher = patch("news_station.signals.requests.post")
        self.mock_post = patcher.start()
        self.addCleanup(patcher.stop)

        self.reader = make_user("reader", "reader")
        self.journalist = make_user("jane", "journalist")
        self.other_journalist = make_user("john", "journalist")
        self.editor = make_user("edith", "editor")

        self.publisher = Publisher.objects.create(name="Daily Planet")
        self.publisher.journalists.add(self.journalist)
        self.publisher.editors.add(self.editor)

        self.approved = Article.objects.create(
            title="Approved",
            content="Body",
            author=self.journalist,
            publisher=self.publisher,
            approved=True,
        )
        self.draft = Article.objects.create(
            title="Draft",
            content="Body",
            author=self.journalist,
            publisher=self.publisher,
        )
        # Creating the approved article fired the signal; start from zero.
        self.mock_post.reset_mock()

    def authenticate(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")


class TokenTests(ApiTestBase):

    def test_token_returned_for_valid_login(self):
        response = self.client.post(
            reverse("api_token"),
            {"username": "reader", "password": "Pass12345!x"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("token", response.data)

    def test_token_rejected_for_wrong_password(self):
        response = self.client.post(
            reverse("api_token"),
            {"username": "reader", "password": "Pass123!"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertNotIn("token", response.data)


class ArticleListTests(ApiTestBase):

    def test_anonymous_gets_401(self):
        response = self.client.get(reverse("api_article_list"))
        self.assertEqual(response.status_code, 401)

    def test_journalist_forbidden_from_subscribed(self):
        self.authenticate(self.journalist)
        response = self.client.get(reverse("api_article_subscribed"))

        self.assertEqual(response.status_code, 403)

    def test_reader_sees_only_subscribed_articles(self):
        Article.objects.create(
            title="Other",
            content="Body",
            author=self.other_journalist,
            approved=True,
        )
        self.reader.subscribed_journalists.add(self.journalist)
        self.authenticate(self.reader)

        response = self.client.get(reverse("api_article_subscribed"))

        self.assertEqual(response.status_code, 200)
        ids = {item["id"] for item in response.data}
        self.assertEqual(ids, {self.approved.pk})


class ReaderApiTests(ApiTestBase):

    def test_reader_can_retrieve_approved_article(self):
        self.authenticate(self.reader)

        response = self.client.get(
            reverse("api_article_detail", args=[self.approved.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["id"], self.approved.pk)

    def test_reader_cannot_create_article(self):
        self.authenticate(self.reader)

        response = self.client.post(
            reverse("api_article_list"),
            {"title": "T", "content": "C"},
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(Article.objects.filter(title="T").exists())

    def test_reader_cannot_edit_article(self):
        self.authenticate(self.reader)

        response = self.client.put(
            reverse("api_article_detail", args=[self.approved.pk]),
            {"title": "edited", "content": "body"},
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        self.approved.refresh_from_db()
        self.assertEqual(self.approved.title, "Approved")

    def test_reader_cannot_delete_article(self):
        self.authenticate(self.reader)

        response = self.client.delete(
            reverse("api_article_detail", args=[self.approved.pk])
        )

        self.assertEqual(response.status_code, 403)
        self.assertTrue(Article.objects.filter(pk=self.approved.pk).exists())

    def test_reader_list_shows_only_approved(self):
        self.authenticate(self.reader)

        response = self.client.get(reverse("api_article_list"))

        self.assertEqual(response.status_code, 200)
        ids = {item["id"] for item in response.data}
        self.assertIn(self.approved.pk, ids)
        self.assertNotIn(self.draft.pk, ids)

    def test_reader_cannot_see_draft_detail(self):
        self.authenticate(self.reader)

        response = self.client.get(
            reverse("api_article_detail", args=[self.draft.pk])
        )

        self.assertEqual(response.status_code, 404)


class JournalistApiTests(ApiTestBase):

    def test_journalist_can_read_other_journalist_approved_article(self):
        self.authenticate(self.other_journalist)

        response = self.client.get(
            reverse("api_article_detail", args=[self.approved.pk])
        )

        self.assertEqual(response.status_code, 200)

    def test_journalist_can_create_article(self):
        self.authenticate(self.journalist)

        response = self.client.post(
            reverse("api_article_list"),
            {"title": "T", "content": "C", "publisher": self.publisher.pk},
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        article = Article.objects.get(title="T")
        self.assertFalse(article.approved)
        self.assertEqual(article.author, self.journalist)
        self.assertEqual(response.data["author"], "jane")

    def test_journalist_cannot_self_approve(self):
        self.authenticate(self.journalist)

        response = self.client.post(
            reverse("api_article_list"),
            {
                "title": "New",
                "content": "C",
                "approved": True,
                "publisher": self.publisher.pk,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("approved", response.data)
        self.assertFalse(Article.objects.filter(title="New").exists())

    def test_independent_article_is_auto_approved(self):
        self.authenticate(self.journalist)

        response = self.client.post(
            reverse("api_article_list"),
            {"title": "Solo", "content": "C"},
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data["approved"])
        self.assertIsNone(response.data.get("approved_by"))
        self.mock_post.assert_called_once()

    def test_journalist_cannot_edit_other_journalists_article(self):
        self.authenticate(self.other_journalist)

        response = self.client.put(
            reverse("api_article_detail", args=[self.approved.pk]),
            {"title": "edited", "content": "body"},
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        self.approved.refresh_from_db()
        self.assertEqual(self.approved.title, "Approved")

    def test_journalist_cannot_delete_other_journalists_article(self):
        self.authenticate(self.other_journalist)

        response = self.client.delete(
            reverse("api_article_detail", args=[self.approved.pk])
        )

        self.assertEqual(response.status_code, 403)
        self.assertTrue(Article.objects.filter(pk=self.approved.pk).exists())

    def test_journalist_edit_resets_approval(self):
        self.authenticate(self.journalist)

        response = self.client.put(
            reverse("api_article_detail", args=[self.approved.pk]),
            {"title": "edited", "content": "body"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.approved.refresh_from_db()
        self.assertEqual(self.approved.title, "edited")
        self.assertFalse(self.approved.approved)


class EditorApiTests(ApiTestBase):

    def other_publisher_article(self, approved):
        other = Publisher.objects.create(name="Gotham Daily")
        other.journalists.add(self.other_journalist)

        return Article.objects.create(
            title="Theirs",
            content="Body",
            author=self.other_journalist,
            publisher=other,
            approved=approved,
        )

    def test_editor_cannot_approve_other_publishers_article(self):
        article = self.other_publisher_article(approved=False)
        self.authenticate(self.editor)

        response = self.client.put(
            reverse("api_article_detail", args=[article.pk]),
            {"title": "Theirs", "content": "Body", "approved": True},
            format="json",
        )

        self.assertEqual(response.status_code, 404)
        article.refresh_from_db()
        self.assertFalse(article.approved)

    def test_editor_cannot_delete_other_publishers_approved_article(self):
        article = self.other_publisher_article(approved=True)
        self.authenticate(self.editor)

        response = self.client.delete(
            reverse("api_article_detail", args=[article.pk])
        )

        self.assertEqual(response.status_code, 403)
        self.assertTrue(Article.objects.filter(pk=article.pk).exists())

    def test_editor_can_approve(self):
        self.authenticate(self.editor)

        response = self.client.put(
            reverse("api_article_detail", args=[self.draft.pk]),
            {"title": "Draft", "content": "Body", "approved": True},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.draft.refresh_from_db()
        self.assertTrue(self.draft.approved)
        self.assertEqual(self.draft.approved_by, self.editor)
        self.mock_post.assert_called_once()

    def test_editor_can_delete(self):
        self.authenticate(self.editor)

        response = self.client.delete(
            reverse("api_article_detail", args=[self.approved.pk])
        )

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Article.objects.filter(pk=self.approved.pk).exists())


class ApprovalSignalTests(ApiTestBase):

    def approve_draft(self):
        self.authenticate(self.editor)
        return self.client.put(
            reverse("api_article_detail", args=[self.draft.pk]),
            {"title": "Draft", "content": "Body", "approved": True},
            format="json",
        )

    def test_approval_emails_subscribers_and_logs_to_api(self):
        self.reader.subscribed_journalists.add(self.journalist)

        with patch("news_station.signals.EmailMessage") as mock_email:
            response = self.approve_draft()

        self.assertEqual(response.status_code, 200)
        mock_email.assert_called_once()
        mock_email.return_value.send.assert_called_once()
        self.assertEqual(
            mock_email.call_args.kwargs["bcc"], [self.reader.email]
        )
        self.mock_post.assert_called_once()
        sent = self.mock_post.call_args.kwargs["json"]
        self.assertEqual(sent["id"], self.draft.pk)

    def test_approving_twice_sends_one_email(self):
        self.reader.subscribed_journalists.add(self.journalist)

        with patch("news_station.signals.EmailMessage") as mock_email:
            first = self.approve_draft()
            second = self.approve_draft()

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(mock_email.return_value.send.call_count, 1)
        self.assertEqual(self.mock_post.call_count, 1)

    def test_api_failure_does_not_undo_approval(self):
        self.mock_post.side_effect = requests.RequestException

        with self.assertLogs("news_station.signals", level="ERROR"):
            response = self.approve_draft()

        self.assertEqual(response.status_code, 200)
        self.draft.refresh_from_db()
        self.assertTrue(self.draft.approved)
        self.mock_post.assert_called_once()


@override_settings(APPROVED_API_KEY="secret")
class ApprovedLogEndpointTests(ApiTestBase):

    def post_to_log(self, **headers):
        return self.client.post(
            reverse("api_approved"),
            {"id": 1, "title": "T", "content": "C"},
            format="json",
            **headers,
        )

    def test_right_key_returns_201(self):
        response = self.post_to_log(HTTP_X_API_KEY="secret")

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "logged")

    def test_wrong_key_returns_403(self):
        response = self.post_to_log(HTTP_X_API_KEY="wrong")

        self.assertEqual(response.status_code, 403)

    def test_missing_key_returns_403(self):
        response = self.post_to_log()

        self.assertEqual(response.status_code, 403)

    @override_settings(APPROVED_API_KEY="")
    def test_no_server_key_rejects_everything(self):
        response = self.post_to_log(HTTP_X_API_KEY="")

        self.assertEqual(response.status_code, 403)


class NewsletterAndPublisherApiTests(ApiTestBase):
    """Read-only newsletter and publisher endpoints."""

    def test_anonymous_gets_401(self):
        for name in ("api_newsletter_list", "api_publisher_list"):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 401, name)

    def test_reader_can_list_newsletters(self):
        Newsletter.objects.create(title="Weekly", author=self.journalist)
        self.authenticate(self.reader)

        response = self.client.get(reverse("api_newsletter_list"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual([n["title"] for n in response.data], ["Weekly"])

    def test_newsletter_lists_only_approved_articles(self):
        newsletter = Newsletter.objects.create(
            title="Weekly", author=self.journalist
        )
        newsletter.articles.add(self.approved, self.draft)
        self.authenticate(self.reader)

        response = self.client.get(reverse("api_newsletter_list"))

        self.assertEqual(response.data[0]["articles"], [self.approved.pk])

    def test_newsletter_endpoint_is_read_only(self):
        self.authenticate(self.journalist)

        response = self.client.post(
            reverse("api_newsletter_list"),
            {"title": "New", "description": "D"},
            format="json",
        )

        self.assertEqual(response.status_code, 405)
        self.assertFalse(Newsletter.objects.filter(title="New").exists())

    def test_publisher_list_includes_editors_and_journalists(self):
        self.authenticate(self.reader)

        response = self.client.get(reverse("api_publisher_list"))

        self.assertEqual(response.status_code, 200)
        publisher = response.data[0]
        self.assertEqual(publisher["name"], "Daily Planet")
        self.assertEqual(
            [u["username"] for u in publisher["journalists"]], ["jane"]
        )
        self.assertEqual(
            [u["username"] for u in publisher["editors"]], ["edith"]
        )
