"""API tests for news_station."""

from unittest.mock import patch

import requests
from django.test import override_settings
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from news_station.models import Article, Publisher
from user_station.models import CustomUser


def make_user(username, role):
    return CustomUser.objects.create_user(
        username, f"{username}@example.com", "Pass12345!x", role=role
    )


class ApiTestBase(APITestCase):
    """Shared users, articles and mocks for the API tests."""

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
        """Send this user's token on every later request."""
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")


class TokenTests(ApiTestBase):
    """
    valid login returns a token, wrong password gives 400

    HINT:
    self.client.post(reverse("api_token"), {"username": ..., "password": ...}).
    Expect 200 with "token" in response.data, then 400.
    """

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
    """
    anonymous gets 401, reader sees only approved articles,
    reader sees only subscribed articles, journalist gets 403 on subscribed
    """

    def test_anonymous_gets_401(self):
        response = self.client.get(reverse("api_article_list"))
        self.assertEqual(response.status_code, 401)

    def test_journalist_forbidden_from_subscribed(self):
        """
        HINT:
        GET api_article_subscribed as journalist. Expect 403.
        a copy of your subscription test with a different user.
        """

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
    """
    reader can't create, reader can't see a draft's detail (404),
    NB! reader gets 403 on PUT and DELETE (not in yet)
    """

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
        """
        HINT:
        GET as reader. Check the draft's id isn't in the results.
        """
        self.authenticate(self.reader)

        response = self.client.get(reverse("api_article_list"))

        self.assertEqual(response.status_code, 200)
        ids = {item["id"] for item in response.data}
        self.assertIn(self.approved.pk, ids)
        self.assertNotIn(self.draft.pk, ids)

    def test_reader_cannot_see_draft_detail(self):
        """
        HINT:
        GET api_article_detail for self.draft. Expect 404.
        """
        self.authenticate(self.reader)

        response = self.client.get(
            reverse("api_article_detail", args=[self.draft.pk])
        )

        self.assertEqual(response.status_code, 404)


class JournalistApiTests(ApiTestBase):
    """
    can create, can't self-approve, can't edit or delete another
    journalist's article, edit resets approval
    """

    def test_journalist_can_create_article(self):
        """
        HINT:
        POST as journalist. Expect 201, approved is False, author is "jane".
        """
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
        """
        HINT:
        POST with "approved": True. Expect 400.
        """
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
        """
        HINT:
        PUT or DELETE as other_journalist on self.approved.
        Expect 403, then check the article is unchanged.
        """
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
        """
        HINT:
        PUT as self.journalist on self.approved.
        Use refresh_from_db() and assert approved is False.
        """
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
    """can approve (and approved_by is set), can delete"""

    def test_editor_can_approve(self):
        """
        PUT as editor on self.draft with approved: True.
        Expect 200, then refresh_from_db() and
        assert approved is True and approved_by == self.editor.
        """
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
        """
        HINT:
        DELETE as editor. Expect 204 and exists() is False.
        """
        self.authenticate(self.editor)

        response = self.client.delete(
            reverse("api_article_detail", args=[self.approved.pk])
        )

        self.assertEqual(response.status_code, 204)
        self.assertFalse(Article.objects.filter(pk=self.approved.pk).exists())


class ApprovalSignalTests(ApiTestBase):
    """
    email and API log on approval, approving twice sends one email,
    an API failure doesn't undo the approval
    """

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
        """
        HINT:
        Approve twice, then assert self.mock_post.call_count == 1
        """
        self.reader.subscribed_journalists.add(self.journalist)

        with patch("news_station.signals.EmailMessage") as mock_email:
            first = self.approve_draft()
            second = self.approve_draft()

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(mock_email.return_value.send.call_count, 1)
        self.assertEqual(self.mock_post.call_count, 1)

    def test_api_failure_does_not_undo_approval(self):
        """
        HINT:
        Set self.mock_post.side_effect = requests.RequestException
        (import requests), approve, expect 200 and approved True.
        """
        self.mock_post.side_effect = requests.RequestException

        with self.assertLogs("news_station.signals", level="ERROR"):
            response = self.approve_draft()

        self.assertEqual(response.status_code, 200)
        self.draft.refresh_from_db()
        self.assertTrue(self.draft.approved)
        self.mock_post.assert_called_once()


@override_settings(APPROVED_API_KEY="secret")
class ApprovedLogEndpointTests(ApiTestBase):
    """Right key gives 201, wrong or missing key gives 403."""

    def post_to_log(self, **headers):
        """POST a sample approved article to the log endpoint."""
        return self.client.post(
            reverse("api_approved"),
            {"id": 1, "title": "T", "content": "C"},
            format="json",
            **headers,
        )

    def test_right_key_returns_201(self):
        """
        HINT:
        POST to reverse("api_approved") with a JSON body and
        HTTP_X_API_KEY="secret". No authenticate() call is needed,
        because this endpoint does not use user tokens.
        """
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
