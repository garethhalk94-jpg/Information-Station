from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model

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
        self.publisher = publisher
        self.editor.editor_publisher = publisher
        self.editor.save()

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
        self.editor_newsletter = Newsletter.objects.create(
            title="House letter", author=self.editor, publisher=publisher
        )
        pk = self.editor_newsletter.pk
        self.editor_edit_url = reverse("edit_newsletter", args=[pk])
        self.editor_delete_url = reverse("delete_newsletter", args=[pk])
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
        before = Newsletter.objects.count()

        get_response = self.client.get(self.create_url)
        post_response = self.client.post(self.create_url, self.form_data())

        self.assertEqual(get_response.status_code, 403)
        self.assertEqual(post_response.status_code, 403)
        self.assertEqual(Newsletter.objects.count(), before)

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

    def test_editor_can_edit_their_publishers_newsletter(self):
        self.client.force_login(self.editor)

        response = self.client.post(
            self.editor_edit_url, self.form_data("Fixed")
        )

        self.assertRedirects(
            response,
            reverse("newsletter_detail", args=[self.editor_newsletter.pk]),
        )

        self.editor_newsletter.refresh_from_db()
        self.assertEqual(self.editor_newsletter.title, "Fixed")
        self.assertEqual(self.editor_newsletter.author, self.editor)

    def test_editor_cannot_edit_an_independent_newsletter(self):
        self.client.force_login(self.editor)

        response = self.client.post(self.edit_url, self.form_data("Hacked"))

        self.assertEqual(response.status_code, 404)
        self.newsletter.refresh_from_db()
        self.assertEqual(self.newsletter.title, "Weekly")

    def test_editor_cannot_delete_an_independent_newsletter(self):
        self.client.force_login(self.editor)

        response = self.client.post(self.delete_url)

        self.assertEqual(response.status_code, 404)
        self.assertTrue(
            Newsletter.objects.filter(pk=self.newsletter.pk).exists()
        )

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

    def test_editor_can_delete_their_publishers_newsletter(self):
        self.client.force_login(self.editor)

        response = self.client.post(self.editor_delete_url)

        self.assertRedirects(response, self.list_url)
        self.assertFalse(
            Newsletter.objects.filter(pk=self.editor_newsletter.pk).exists()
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

    def test_editor_can_create_newsletter_for_their_publisher(self):
        self.client.force_login(self.editor)

        self.client.post(self.create_url, self.form_data("Fresh"))

        created = Newsletter.objects.get(title="Fresh")
        self.assertEqual(created.author, self.editor)
        self.assertEqual(created.publisher, self.publisher)

    def test_editor_without_publisher_cannot_create_newsletter(self):
        self.client.force_login(make_user("lonely", "editor"))

        response = self.client.get(self.create_url)

        self.assertEqual(response.status_code, 403)

    def test_editor_form_offers_only_their_publishers_articles(self):
        solo = Article.objects.create(
            title="Solo", content="Body", author=self.other
        )  # no publisher, so it is published immediately

        offered = NewsletterForm(user=self.editor).fields["articles"].queryset

        self.assertIn(self.approved, offered)
        self.assertNotIn(solo, offered)


class ReviewTests(NoNetworkTestCase):

    def setUp(self):
        super().setUp()
        self.reader = make_user("reader", "reader")
        self.journalist = make_user("jane", "journalist")
        self.editor = make_user("edith", "editor")

        publisher = Publisher.objects.create(name="Daily Planet")
        publisher.journalists.add(self.journalist)
        publisher.editors.add(self.editor)
        self.pending = Article.objects.create(
            title="Pending",
            content="Body",
            author=self.journalist,
            publisher=publisher,
        )
        self.published = Article.objects.create(
            title="Published",
            content="Body",
            author=self.journalist,
            publisher=publisher,
            approved=True,
        )
        Article.objects.create(
            title="Solo", content="Body", author=self.journalist
        )

        self.queue_url = reverse("review_queue")
        self.approve_url = reverse("approve_article", args=[self.pending.pk])
        self.mock_post.reset_mock()  # setUp fired the signal

    # ---- review queue

    def test_anonymous_is_redirected_from_queue(self):
        response = self.client.get(self.queue_url)

        self.assertEqual(response.status_code, 302)

    def test_reader_cannot_open_queue(self):
        self.client.force_login(self.reader)

        self.assertEqual(self.client.get(self.queue_url).status_code, 403)

    def test_journalist_cannot_open_queue(self):
        self.client.force_login(self.journalist)

        self.assertEqual(self.client.get(self.queue_url).status_code, 403)

    def test_editor_sees_only_pending_articles(self):
        self.client.force_login(self.editor)

        response = self.client.get(self.queue_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["articles"]), [self.pending])

    # ---- approve

    def test_approve_requires_post(self):
        self.client.force_login(self.editor)

        response = self.client.get(self.approve_url)

        self.assertEqual(response.status_code, 405)
        self.pending.refresh_from_db()
        self.assertFalse(self.pending.approved)

    def test_editor_can_approve(self):
        self.client.force_login(self.editor)

        response = self.client.post(self.approve_url)

        self.assertRedirects(response, self.queue_url)
        self.pending.refresh_from_db()
        self.assertTrue(self.pending.approved)
        self.assertEqual(self.pending.approved_by, self.editor)
        self.mock_post.assert_called_once()

    def test_approving_already_approved_does_nothing(self):
        self.client.force_login(self.editor)

        response = self.client.post(
            reverse("approve_article", args=[self.published.pk])
        )

        self.assertRedirects(response, self.queue_url)
        self.published.refresh_from_db()
        self.assertIsNone(self.published.approved_by)
        self.mock_post.assert_not_called()

    def test_reader_cannot_approve(self):
        self.client.force_login(self.reader)

        response = self.client.post(self.approve_url)

        self.assertEqual(response.status_code, 403)
        self.pending.refresh_from_db()
        self.assertFalse(self.pending.approved)
        self.mock_post.assert_not_called()

    def test_journalist_cannot_approve(self):
        self.client.force_login(self.journalist)

        response = self.client.post(self.approve_url)

        self.assertEqual(response.status_code, 403)
        self.pending.refresh_from_db()
        self.assertFalse(self.pending.approved)

    def test_anonymous_cannot_approve(self):
        response = self.client.post(self.approve_url)

        self.assertEqual(response.status_code, 302)
        self.pending.refresh_from_db()
        self.assertFalse(self.pending.approved)

    def test_editor_cannot_approve_other_publishers_article(self):
        other = Publisher.objects.create(name="Gotham Daily")
        other.journalists.add(self.journalist)
        theirs = Article.objects.create(
            title="Theirs",
            content="Body",
            author=self.journalist,
            publisher=other,
        )
        self.client.force_login(self.editor)

        response = self.client.post(
            reverse("approve_article", args=[theirs.pk])
        )

        self.assertEqual(response.status_code, 404)
        theirs.refresh_from_db()
        self.assertFalse(theirs.approved)
        self.assertNotIn(
            theirs, self.client.get(self.queue_url).context["articles"]
        )


class SubscriptionTests(NoNetworkTestCase):
    def setUp(self):
        super().setUp()
        self.reader = make_user("reader", "reader")
        self.bystander = make_user("bystander", "reader")
        self.journalist = make_user("jane", "journalist")
        self.editor = make_user("edith", "editor")

        self.publisher = Publisher.objects.create(name="Daily Planet")
        self.publisher.journalists.add(self.journalist)
        self.publisher.editors.add(self.editor)

        pub_pk = self.publisher.pk
        jour_pk = self.journalist.pk
        self.sub_publisher = reverse("subscribe_publisher", args=[pub_pk])
        self.unsub_publisher = reverse("unsubscribe_publisher", args=[pub_pk])
        self.sub_journalist = reverse("subscribe_journalist", args=[jour_pk])
        self.unsub_journalist = reverse(
            "unsubscribe_journalist", args=[jour_pk]
        )

    def test_reader_can_subscribe_to_publisher(self):
        self.client.force_login(self.reader)

        response = self.client.post(self.sub_publisher)

        self.assertRedirects(
            response, reverse("publisher_detail", args=[self.publisher.pk])
        )
        self.assertIn(self.publisher, self.reader.subscribed_publishers.all())

    def test_reader_can_subscribe_to_journalist(self):
        self.client.force_login(self.reader)

        response = self.client.post(self.sub_journalist)

        self.assertRedirects(
            response, reverse("journalist_detail", args=[self.journalist.pk])
        )
        self.assertIn(
            self.journalist, self.reader.subscribed_journalists.all()
        )

    def test_reader_can_unsubscribe_from_publisher(self):
        self.reader.subscribed_publishers.add(self.publisher)
        self.client.force_login(self.reader)

        self.client.post(self.unsub_publisher)

        self.assertEqual(self.reader.subscribed_publishers.count(), 0)

    def test_reader_can_unsubscribe_from_journalist(self):
        self.reader.subscribed_journalists.add(self.journalist)
        self.client.force_login(self.reader)

        self.client.post(self.unsub_journalist)

        self.assertEqual(self.reader.subscribed_journalists.count(), 0)

    def test_journalist_cannot_subscribe(self):
        self.client.force_login(self.journalist)

        response = self.client.post(self.sub_publisher)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.journalist.subscribed_publishers.count(), 0)

    def test_editor_cannot_subscribe(self):
        self.client.force_login(self.editor)

        response = self.client.post(self.sub_journalist)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.editor.subscribed_journalists.count(), 0)

    def test_subscribe_requires_post(self):
        self.client.force_login(self.reader)

        response = self.client.get(self.sub_publisher)

        self.assertEqual(response.status_code, 405)
        self.assertEqual(self.reader.subscribed_publishers.count(), 0)

    def test_anonymous_is_redirected_from_subscribe(self):
        response = self.client.post(self.sub_publisher)

        self.assertEqual(response.status_code, 302)

    def test_cannot_follow_a_non_journalist(self):
        self.client.force_login(self.reader)

        response = self.client.post(
            reverse("subscribe_journalist", args=[self.editor.pk])
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.reader.subscribed_journalists.count(), 0)

    def test_publisher_page_shows_subscription_state(self):
        self.client.force_login(self.reader)
        url = reverse("publisher_detail", args=[self.publisher.pk])

        self.assertFalse(self.client.get(url).context["is_subscribed"])
        self.client.post(self.sub_publisher)
        self.assertTrue(self.client.get(url).context["is_subscribed"])

    def approve_new_article(self):
        """Create a pending publisher article, approve it, return the mock."""
        article = Article.objects.create(
            title="News",
            content="Body",
            author=self.journalist,
            publisher=self.publisher,
        )
        self.client.force_login(self.editor)
        with patch("news_station.signals.EmailMessage") as mock_email:
            self.client.post(reverse("approve_article", args=[article.pk]))
        return mock_email

    def test_publisher_subscriber_is_emailed_on_approval(self):
        self.reader.subscribed_publishers.add(self.publisher)

        mock_email = self.approve_new_article()

        mock_email.assert_called_once()
        self.assertEqual(
            mock_email.call_args.kwargs["bcc"], [self.reader.email]
        )

    def test_journalist_subscriber_is_emailed_on_approval(self):
        self.reader.subscribed_journalists.add(self.journalist)

        mock_email = self.approve_new_article()

        self.assertEqual(
            mock_email.call_args.kwargs["bcc"], [self.reader.email]
        )

    def test_subscriber_to_both_is_emailed_once(self):
        self.reader.subscribed_publishers.add(self.publisher)
        self.reader.subscribed_journalists.add(self.journalist)

        mock_email = self.approve_new_article()

        self.assertEqual(
            mock_email.call_args.kwargs["bcc"], [self.reader.email]
        )

    def test_no_subscribers_means_no_email(self):
        mock_email = self.approve_new_article()

        mock_email.assert_not_called()

    def test_feed_shows_only_subscribed_articles(self):
        mine = Article.objects.create(
            title="Mine",
            content="B",
            author=self.journalist,
            publisher=self.publisher,
            approved=True,
        )
        other = make_user("john", "journalist")
        Article.objects.create(title="Other", content="B", author=other)
        self.reader.subscribed_journalists.add(self.journalist)
        self.client.force_login(self.reader)

        response = self.client.get(reverse("my_feed"))

        self.assertEqual(list(response.context["articles"]), [mine])

    def test_feed_has_no_duplicates(self):
        article = Article.objects.create(
            title="Both",
            content="B",
            author=self.journalist,
            publisher=self.publisher,
            approved=True,
        )
        self.reader.subscribed_journalists.add(self.journalist)
        self.reader.subscribed_publishers.add(self.publisher)
        self.client.force_login(self.reader)

        response = self.client.get(reverse("my_feed"))

        self.assertEqual(list(response.context["articles"]), [article])

    def test_feed_is_for_readers_only(self):
        self.client.force_login(self.journalist)
        self.assertEqual(self.client.get(reverse("my_feed")).status_code, 403)


class StaffManagementTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(
            "pub", password="x", role="publisher"
        )
        self.publisher = Publisher.objects.create(
            name="Daily", owner=self.owner
        )
        self.editor = User.objects.create_user(
            "ed", password="x", role="editor"
        )
        self.journalist = User.objects.create_user(
            "jo", password="x", role="journalist"
        )
        self.reader = User.objects.create_user(
            "rd", password="x", role="reader"
        )
        self.client.login(username="pub", password="x")

    def add(self, username, role):
        return self.client.post(
            reverse("add_staff"), {"username": username, "role": role}
        )

    def test_add_editor(self):
        self.add("ed", "editor")
        self.editor.refresh_from_db()
        self.assertEqual(self.editor.editor_publisher, self.publisher)

    def test_add_journalist(self):
        self.add("jo", "journalist")
        self.assertIn(self.journalist, self.publisher.journalists.all())

    def test_cannot_add_wrong_role_or_unknown_user(self):
        self.add("rd", "editor")
        self.add("nobody", "journalist")
        self.assertEqual(self.publisher.editors.count(), 0)
        self.assertEqual(self.publisher.journalists.count(), 0)

    def test_editor_at_another_publisher_is_refused(self):
        other = Publisher.objects.create(name="Other")
        self.editor.editor_publisher = other
        self.editor.save()
        self.add("ed", "editor")
        self.editor.refresh_from_db()
        self.assertEqual(self.editor.editor_publisher, other)

    def test_remove_staff(self):
        self.add("ed", "editor")
        self.add("jo", "journalist")
        self.client.post(reverse("remove_staff", args=[self.editor.pk]))
        self.client.post(reverse("remove_staff", args=[self.journalist.pk]))
        self.assertEqual(self.publisher.editors.count(), 0)
        self.assertEqual(self.publisher.journalists.count(), 0)

    def test_only_publishers_can_manage(self):
        for name in ("ed", "jo", "rd"):
            self.client.login(username=name, password="x")
            self.assertEqual(
                self.client.get(reverse("manage_publisher")).status_code, 403
            )
        self.client.logout()
        self.assertEqual(
            self.client.get(reverse("manage_publisher")).status_code, 302
        )
