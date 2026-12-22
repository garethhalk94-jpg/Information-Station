"""Tests for user_station: roles, registration, login and password reset."""

from datetime import timedelta

from django.contrib.auth.models import Group
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from news_station.models import Publisher
from user_station.models import CustomUser, ResetToken
from user_station.password_reset import create_reset_token, get_valid_token
from user_station.roles import ROLE_PERMISSIONS, get_role_group

PASSWORD = "Pass12345!x"
NEW_PASSWORD = "N3w-Passw0rd-Here!"


def make_user(username, role="reader"):
    return CustomUser.objects.create_user(
        username, f"{username}@example.com", PASSWORD, role=role
    )


class RoleAndGroupTests(TestCase):
    def group_names(self, user):
        return list(user.groups.values_list("name", flat=True))

    def test_each_role_joins_its_matching_group(self):
        expected = {
            "reader": "Readers",
            "editor": "Editors",
            "journalist": "Journalists",
            "publisher": "Publishers",
        }
        for role, group_name in expected.items():
            user = make_user(f"user_{role}", role)
            self.assertEqual(self.group_names(user), [group_name])

    def test_group_permission_counts(self):
        counts = {
            "Readers": 2,
            "Journalists": 8,
            "Editors": 7,
            "Publishers": 2,
        }
        self.assertEqual(set(counts), set(ROLE_PERMISSIONS))
        for name, expected in counts.items():
            group = get_role_group(name)
            self.assertEqual(group.permissions.count(), expected, name)

    def test_unknown_role_name_is_rejected(self):
        with self.assertRaises(ValueError):
            get_role_group("Admins")

    def test_groups_are_not_duplicated(self):
        make_user("one")
        make_user("two")
        self.assertEqual(Group.objects.filter(name="Readers").count(), 1)

    def test_changing_role_moves_user_to_the_new_group(self):
        user = make_user("jane", "reader")
        user.role = CustomUser.Role.JOURNALIST
        user.save()
        self.assertEqual(self.group_names(user), ["Journalists"])

    def test_reader_keeps_subscriptions_when_saved(self):
        reader = make_user("rob", "reader")
        reader.subscribed_publishers.add(Publisher.objects.create(name="P"))
        reader.subscribed_journalists.add(make_user("jane", "journalist"))

        reader.save()

        self.assertEqual(reader.subscribed_publishers.count(), 1)
        self.assertEqual(reader.subscribed_journalists.count(), 1)

    def test_non_reader_loses_subscriptions(self):
        user = make_user("rob", "reader")
        user.subscribed_publishers.add(Publisher.objects.create(name="P"))
        user.subscribed_journalists.add(make_user("jane", "journalist"))

        user.role = CustomUser.Role.JOURNALIST
        user.save()

        self.assertEqual(user.subscribed_publishers.count(), 0)
        self.assertEqual(user.subscribed_journalists.count(), 0)

    def test_role_properties(self):
        reader = make_user("r", "reader")
        editor = make_user("e", "editor")
        journalist = make_user("j", "journalist")

        self.assertTrue(reader.is_reader)
        self.assertFalse(reader.is_editor)
        self.assertTrue(editor.is_editor)
        self.assertFalse(editor.is_journalist)
        self.assertTrue(journalist.is_journalist)
        self.assertFalse(journalist.is_reader)

    def test_non_editor_loses_publisher_assignment(self):
        publisher = Publisher.objects.create(name="Daily Planet")
        user = make_user("edith", "editor")
        user.editor_publisher = publisher
        user.save()
        self.assertEqual(user.editor_publisher, publisher)

        user.role = CustomUser.Role.JOURNALIST
        user.save()

        user.refresh_from_db()
        self.assertIsNone(user.editor_publisher)


class RegistrationTests(TestCase):
    def setUp(self):
        self.url = reverse("register")

    def data(self, **overrides):
        data = {
            "username": "newuser",
            "email": "new@example.com",
            "password": "Tr1cky-Pa55word!",
            "password_confirm": "Tr1cky-Pa55word!",
            "account_type": "reader",
        }
        data.update(overrides)
        return data

    def assert_not_created(self, username="newuser"):
        self.assertFalse(CustomUser.objects.filter(username=username).exists())

    def test_register_page_loads(self):
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_reader_can_register_and_is_logged_in(self):
        response = self.client.post(self.url, self.data())

        self.assertRedirects(response, reverse("home"))
        user = CustomUser.objects.get(username="newuser")
        self.assertEqual(user.role, "reader")
        self.assertEqual(
            list(user.groups.values_list("name", flat=True)), ["Readers"]
        )
        self.assertEqual(self.client.session["_auth_user_id"], str(user.pk))

    def test_journalist_can_register(self):
        self.client.post(self.url, self.data(account_type="journalist"))

        user = CustomUser.objects.get(username="newuser")
        self.assertEqual(
            list(user.groups.values_list("name", flat=True)),
            ["Journalists"],
        )

    def test_editor_can_register_with_no_publisher(self):
        self.client.post(self.url, self.data(account_type="editor"))
        user = CustomUser.objects.get(username="newuser")
        self.assertTrue(user.is_editor)
        self.assertIsNone(user.editor_publisher)

    def test_publisher_registration_creates_publisher(self):
        self.client.post(
            self.url,
            self.data(account_type="publisher", publisher_name="Daily News"),
        )
        publisher = Publisher.objects.get(name="Daily News")
        self.assertTrue(publisher.owner.is_publisher)

    def test_publisher_needs_a_unique_name(self):
        Publisher.objects.create(name="Daily News")
        for name in ("", "daily news"):
            response = self.client.post(
                self.url,
                self.data(account_type="publisher", publisher_name=name),
            )
            self.assertEqual(response.status_code, 200)
        self.assertFalse(CustomUser.objects.filter(role="publisher").exists())

    def test_invalid_role_is_rejected(self):
        response = self.client.post(self.url, self.data(account_type="admin"))

        self.assertContains(response, "Please choose an account type")
        self.assert_not_created()

    def test_duplicate_username_is_rejected(self):
        make_user("newuser")

        response = self.client.post(self.url, self.data())

        self.assertContains(response, "Username is already in use")
        self.assertEqual(CustomUser.objects.count(), 1)

    def test_duplicate_email_is_rejected(self):
        make_user("someone")

        response = self.client.post(
            self.url, self.data(email="someone@example.com")
        )

        self.assertContains(response, "Email is already in use")
        self.assert_not_created()

    def test_mismatched_passwords_are_rejected(self):
        response = self.client.post(
            self.url, self.data(password_confirm="Different-Pa55word!")
        )

        self.assertContains(response, "do not match")
        self.assert_not_created()

    def test_weak_password_is_rejected(self):
        response = self.client.post(
            self.url,
            self.data(password="12345678", password_confirm="12345678"),
        )

        self.assertEqual(response.status_code, 200)
        self.assert_not_created()

    def test_invalid_email_is_rejected(self):
        response = self.client.post(self.url, self.data(email="not-an-email"))

        self.assertContains(response, "Please enter a valid email")
        self.assert_not_created()


class LoginLogoutTests(TestCase):
    def setUp(self):
        self.user = make_user("jane", "journalist")
        self.login_url = reverse("login")

    def test_login_page_loads(self):
        self.assertEqual(self.client.get(self.login_url).status_code, 200)

    def test_valid_login_redirects_home(self):
        response = self.client.post(
            self.login_url, {"username": "jane", "password": PASSWORD}
        )

        self.assertRedirects(response, reverse("home"))
        self.assertEqual(
            self.client.session["_auth_user_id"], str(self.user.pk)
        )

    def test_wrong_password_shows_error(self):
        response = self.client.post(
            self.login_url, {"username": "jane", "password": "wrong"}
        )

        self.assertContains(response, "Invalid username or password")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_unknown_user_gets_the_same_error(self):
        response = self.client.post(
            self.login_url, {"username": "nobody", "password": PASSWORD}
        )

        self.assertContains(response, "Invalid username or password")

    def test_logout_requires_post(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("logout"))

        self.assertEqual(response.status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)

    def test_logout_logs_the_user_out(self):
        self.client.force_login(self.user)

        response = self.client.post(reverse("logout"))

        self.assertRedirects(response, self.login_url)
        self.assertNotIn("_auth_user_id", self.client.session)


class PasswordResetTests(TestCase):
    def setUp(self):
        self.user = make_user("jane")
        self.forgot_url = reverse("forgot_password")

    def test_known_email_is_sent_a_reset_link(self):
        response = self.client.post(
            self.forgot_url, {"email": "jane@example.com"}
        )

        self.assertRedirects(response, reverse("login"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["jane@example.com"])
        self.assertIn("/reset-password/", mail.outbox[0].body)

    def test_unknown_email_gets_the_same_response_and_no_email(self):
        response = self.client.post(
            self.forgot_url, {"email": "nobody@example.com"}
        )

        self.assertRedirects(response, reverse("login"))
        self.assertEqual(len(mail.outbox), 0)

    def test_valid_token_resets_the_password_once(self):
        raw = create_reset_token(self.user)
        url = reverse("reset_password", args=[raw])
        data = {"password": NEW_PASSWORD, "password_confirm": NEW_PASSWORD}

        response = self.client.post(url, data)

        self.assertRedirects(response, reverse("login"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW_PASSWORD))
        # The link cannot be used a second time.
        again = self.client.post(url, data)
        self.assertRedirects(again, self.forgot_url)

    def test_expired_token_is_rejected(self):
        raw = create_reset_token(self.user)
        ResetToken.objects.update(
            expiry_date=timezone.now() - timedelta(minutes=1)
        )

        response = self.client.get(reverse("reset_password", args=[raw]))

        self.assertRedirects(response, self.forgot_url)

    def test_mismatched_passwords_do_not_change_the_password(self):
        raw = create_reset_token(self.user)

        response = self.client.post(
            reverse("reset_password", args=[raw]),
            {"password": NEW_PASSWORD, "password_confirm": "Different-1!"},
        )

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))
        self.assertIsNotNone(get_valid_token(raw))

    def test_newer_link_invalidates_the_older_one(self):
        first = create_reset_token(self.user)
        second = create_reset_token(self.user)

        self.assertIsNone(get_valid_token(first))
        self.assertIsNotNone(get_valid_token(second))

    def test_only_the_hash_of_the_token_is_stored(self):
        raw = create_reset_token(self.user)

        self.assertFalse(ResetToken.objects.filter(token=raw).exists())
        self.assertEqual(ResetToken.objects.count(), 1)
