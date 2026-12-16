from unittest.mock import patch

from django.contrib.sessions.models import Session
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from .models import User

PASSWORD = "Uma-senha-de-teste_876!"


class AuthAPITests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)

    def token(self, client=None):
        client = client or self.client
        response = client.get(reverse("accounts:csrf"))
        self.assertEqual(response.status_code, 200)
        return response.json()["csrfToken"]

    def post(self, name, data=None, **headers):
        return self.client.post(
            reverse(f"accounts:{name}"), data or {}, format="json",
            HTTP_X_CSRFTOKEN=self.token(), **headers,
        )

    def register(self, **changes):
        data = {"first_name": "Gustavo", "email": "pessoa@example.com", "password": PASSWORD, "password_confirmation": PASSWORD}
        data.update(changes)
        return self.post("register", data)

    def create_user(self, **changes):
        data = {"email": "pessoa@example.com", "password": PASSWORD}
        data.update(changes)
        return User.objects.create_user(**data)

    def login(self, **changes):
        data = {"email": "pessoa@example.com", "password": PASSWORD}
        data.update(changes)
        return self.post("login", data)

    def patch_name(self, data):
        return self.client.patch(
            reverse("accounts:me"), data, format="json", HTTP_X_CSRFTOKEN=self.token(),
        )

    def test_csrf_endpoint_sets_http_only_cookie_and_is_not_cached(self):
        response = self.client.get(reverse("accounts:csrf"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("csrfToken", response.json())
        cookie = response.cookies["csrftoken"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertIn("no-store", response["Cache-Control"])

    def test_valid_registration_hashes_password_without_logging_in(self):
        response = self.register()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(set(response.json()), {"detail"})
        user = User.objects.get(email="pessoa@example.com")
        self.assertEqual(user.first_name, "Gustavo")
        self.assertTrue(user.check_password(PASSWORD))
        self.assertNotEqual(user.password, PASSWORD)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertEqual(self.client.get(reverse("accounts:me")).status_code, 403)

    def test_all_configured_password_validators_are_applied(self):
        for password in ("abc", "8675309123456", "password123", "pessoa@example.com"):
            with self.subTest(password_kind=len(password)):
                response = self.register(password=password, password_confirmation=password)
                self.assertEqual(response.status_code, 400)
                self.assertIn("password", response.json())
        self.assertFalse(User.objects.exists())

    def test_password_confirmation_must_match(self):
        response = self.register(password_confirmation="Outra-senha_998!")
        self.assertEqual(response.status_code, 400)
        self.assertIn("password_confirmation", response.json())
        self.assertFalse(User.objects.exists())

    def test_email_normalization_and_case_insensitive_duplicate(self):
        response = self.register(email="  Pessoa@EXAMPLE.COM  ")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(User.objects.get().email, "pessoa@example.com")
        for email in ("pessoa@example.com", "PESSOA@example.com"):
            with self.subTest(email=email):
                response = self.register(email=email)
                self.assertEqual(response.status_code, 400)
                self.assertIn("email", response.json())
        self.assertEqual(User.objects.count(), 1)

    def test_public_registration_rejects_administrative_fields(self):
        response = self.register(is_staff=True, is_superuser=True, is_active=True, groups=[], user_permissions=[])
        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.exists())

    def test_required_fields_and_invalid_email(self):
        for data in ({}, {"first_name": "Gustavo", "email": "inválido", "password": PASSWORD, "password_confirmation": PASSWORD}):
            response = self.post("register", data)
            self.assertEqual(response.status_code, 400)
            self.assertIn("email", response.json())

    def test_password_spaces_are_preserved(self):
        password = f"  {PASSWORD}  "
        self.assertEqual(self.register(password=password, password_confirmation=password).status_code, 201)
        self.assertEqual(self.login(password=password).status_code, 200)
        self.assertEqual(self.login(password=password.strip()).status_code, 401)

    def test_login_uses_email_without_case_distinction_and_http_only_session(self):
        user = self.create_user()
        response = self.login(email="  PESSOA@Example.COM  ")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"user": {"id": user.pk, "email": user.email, "first_name": "", "photo_url": None}})
        cookie = response.cookies["sessionid"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertIn("no-store", response["Cache-Control"])

    def test_invalid_login_does_not_disclose_account_existence_or_inactive_state(self):
        self.create_user()
        known = self.login(password="Senha-incorreta_998!")
        unknown = self.login(email="inexistente@example.com")
        self.assertEqual(known.status_code, 401)
        self.assertEqual(unknown.status_code, 401)
        self.assertEqual(known.json(), unknown.json())
        User.objects.update(is_active=False)
        inactive = self.login()
        self.assertEqual(inactive.status_code, 401)
        self.assertEqual(inactive.json(), known.json())

    def test_remember_session_renews_on_authenticated_activity_only(self):
        self.create_user()
        with patch("accounts.middleware.time", return_value=10000):
            response = self.login(remember_me=True)
        cookie = response.cookies["sessionid"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["max-age"], 30 * 86400)
        session = Session.objects.get(pk=cookie.value)
        self.assertEqual(session.get_decoded()["renewed_at"], 10000)
        with patch("accounts.middleware.time", return_value=10060):
            self.assertNotIn("sessionid", self.client.get(reverse("accounts:me")).cookies)
        with patch("accounts.middleware.time", return_value=14000):
            self.assertNotIn("sessionid", self.client.get(reverse("accounts:csrf")).cookies)
            renewal = self.client.get(reverse("accounts:me"))
        self.assertEqual(renewal.cookies["sessionid"]["max-age"], 30 * 86400)
        session.refresh_from_db()
        self.assertEqual(session.get_decoded()["renewed_at"], 14000)
        self.assertEqual(self.post("logout").status_code, 200)
        self.assertFalse(Session.objects.filter(pk=cookie.value).exists())

    def test_unchecking_remember_restores_normal_duration(self):
        self.create_user()
        self.login(remember_me=True)
        for options in ({"remember_me": False}, {}):
            response = self.login(**options)
            self.assertEqual(response.cookies["sessionid"]["max-age"], 8 * 3600)
            self.assertNotIn("sessionid", self.client.get(reverse("accounts:me")).cookies)
        self.assertEqual(self.login(remember_me="maybe").status_code, 400)

    def test_me_requires_authentication_and_only_returns_basic_fields(self):
        response = self.client.get(reverse("accounts:me"))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "not_authenticated")
        user = self.create_user()
        self.login()
        response = self.client.get(reverse("accounts:me"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["id"], user.pk)
        self.assertEqual(set(response.json()["user"]), {"id", "email", "first_name", "photo_url"})
        self.assertIn("no-store", response["Cache-Control"])

    def test_logout_deletes_session_and_old_cookie_cannot_be_reused(self):
        self.create_user()
        self.login()
        old_session = self.client.cookies["sessionid"].value
        self.assertTrue(Session.objects.filter(session_key=old_session).exists())
        self.assertEqual(self.post("logout").status_code, 200)
        self.assertFalse(Session.objects.filter(session_key=old_session).exists())
        self.assertEqual(self.client.get(reverse("accounts:me")).status_code, 403)
        stale_client = APIClient(enforce_csrf_checks=True)
        stale_client.cookies["sessionid"] = old_session
        self.assertEqual(stale_client.get(reverse("accounts:me")).status_code, 403)

    def test_anonymous_login_and_registration_require_csrf(self):
        for name in ("login", "register"):
            for with_cookie in (False, True):
                with self.subTest(endpoint=name, with_cookie=with_cookie):
                    client = APIClient(enforce_csrf_checks=True)
                    if with_cookie:
                        self.token(client)
                    response = client.post(reverse(f"accounts:{name}"), {}, format="json")
                    self.assertEqual(response.status_code, 403)
                    self.assertEqual(response.json()["code"], "csrf_failed")
        self.assertFalse(User.objects.exists())

    def test_authenticated_logout_requires_csrf(self):
        self.create_user()
        self.login()
        response = self.client.post(reverse("accounts:logout"), {}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "csrf_failed")
        self.assertEqual(self.client.get(reverse("accounts:me")).status_code, 200)

    def test_wrong_csrf_token_and_untrusted_origin_are_rejected(self):
        for name in ("login", "register"):
            token = self.token()
            invalid = self.client.post(reverse(f"accounts:{name}"), {}, format="json", HTTP_X_CSRFTOKEN="x" * 64)
            self.assertEqual(invalid.status_code, 403)
            forbidden_origin = self.client.post(
                reverse(f"accounts:{name}"), {}, format="json", HTTP_X_CSRFTOKEN=token,
                HTTP_ORIGIN="https://origem-nao-permitida.example",
            )
            self.assertEqual(forbidden_origin.status_code, 403)
            self.assertEqual(forbidden_origin.json()["code"], "csrf_failed")

    def test_trusted_frontend_origin_can_register(self):
        response = self.post("register", {"first_name": "Gustavo", "email": "pessoa@example.com", "password": PASSWORD, "password_confirmation": PASSWORD}, HTTP_ORIGIN="http://localhost:5173")
        self.assertEqual(response.status_code, 201)

    def test_login_rotates_csrf_and_session_key(self):
        self.create_user()
        anonymous = self.client.session
        anonymous["marker"] = "preservado"
        anonymous.save()
        old_session = anonymous.session_key
        old_token = self.token()
        old_cookie = self.client.cookies["csrftoken"].value
        self.assertEqual(self.login().status_code, 200)
        self.assertNotEqual(self.client.cookies["sessionid"].value, old_session)
        self.assertNotEqual(self.client.cookies["csrftoken"].value, old_cookie)
        stale = self.client.post(reverse("accounts:logout"), {}, format="json", HTTP_X_CSRFTOKEN=old_token)
        self.assertEqual(stale.status_code, 403)
        self.assertEqual(self.post("logout").status_code, 200)

    def test_expired_server_session_cannot_access_me(self):
        self.create_user()
        self.login()
        from django.utils import timezone
        Session.objects.filter(session_key=self.client.cookies["sessionid"].value).update(expire_date=timezone.now())
        response = self.client.get(reverse("accounts:me"))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "not_authenticated")

    def test_login_has_basic_throttling_and_does_not_trust_forwarded_for(self):
        for index in range(10):
            response = self.post("login", {"email": "inexistente@example.com", "password": PASSWORD}, HTTP_X_FORWARDED_FOR=f"192.0.2.{index}")
            self.assertEqual(response.status_code, 401)
        response = self.post("login", {"email": "inexistente@example.com", "password": PASSWORD}, HTTP_X_FORWARDED_FOR="198.51.100.1")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()["code"], "throttled")
        self.assertIn("Retry-After", response)

    def test_registration_has_independent_basic_throttling(self):
        for _ in range(5):
            self.assertEqual(self.post("register", {}).status_code, 400)
        response = self.post("register", {})
        self.assertEqual(response.status_code, 429)
        self.assertIn("Retry-After", response)
        self.assertEqual(self.login(email="inexistente@example.com").status_code, 401)

    def test_logout_is_post_only(self):
        self.create_user()
        self.login()
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        self.assertEqual(self.client.get(reverse("accounts:me")).status_code, 200)

    def test_unexpected_exception_does_not_expose_credentials_or_internal_message(self):
        with patch("accounts.views.authenticate", side_effect=RuntimeError("senha-e-segredo-interno")):
            with self.assertLogs("config.exceptions", level="ERROR") as logs:
                response = self.login()
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json()["code"], "server_error")
        self.assertNotIn("senha-e-segredo-interno", response.content.decode())
        self.assertNotIn(PASSWORD, response.content.decode())
        self.assertNotIn("senha-e-segredo-interno", " ".join(logs.output))

    def test_registration_requires_a_display_name(self):
        response = self.post("register", {
            "email": "pessoa@example.com", "password": PASSWORD, "password_confirmation": PASSWORD,
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn("first_name", response.json())
        self.assertFalse(User.objects.exists())

    def test_registration_rejects_blank_null_and_long_names(self):
        for name in ("", "   ", "\t \n", None, "G" * 151):
            with self.subTest(name_length=len(name) if name is not None else None):
                response = self.register(first_name=name)
                self.assertEqual(response.status_code, 400)
                self.assertIn("first_name", response.json())
        self.assertFalse(User.objects.exists())

    def test_registration_trims_name_and_preserves_accents_spaces_hyphens_and_apostrophes(self):
        name = "Ana-María  d’Ávila O'Connor"
        response = self.register(first_name=f"  {name}  ")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(User.objects.get().first_name, name)
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["first_name"], name)
        self.assertEqual(self.client.get(reverse("accounts:me")).json()["user"]["first_name"], name)

    def test_registration_accepts_name_at_database_length_limit(self):
        name = "Á" * 150
        self.assertEqual(self.register(first_name=name).status_code, 201)
        self.assertEqual(User.objects.get().first_name, name)

    def test_nameless_legacy_user_can_edit_name_without_losing_password_or_session(self):
        user = self.create_user()
        original_password = user.password
        self.assertEqual(self.login().json()["user"]["first_name"], "")
        self.assertEqual(self.client.get(reverse("accounts:me")).json()["user"]["first_name"], "")
        session_key = self.client.cookies["sessionid"].value
        original_session = Session.objects.get(session_key=session_key)

        response = self.patch_name({"first_name": "  Gustavo  "})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"user": {"id": user.pk, "email": user.email, "first_name": "Gustavo", "photo_url": None}})
        user.refresh_from_db()
        self.assertEqual(user.first_name, "Gustavo")
        self.assertEqual(user.password, original_password)
        self.assertTrue(user.check_password(PASSWORD))
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertEqual(self.client.cookies["sessionid"].value, session_key)
        updated_session = Session.objects.get(session_key=session_key)
        self.assertEqual(updated_session.session_data, original_session.session_data)
        self.assertEqual(updated_session.expire_date, original_session.expire_date)

        reloaded_client = APIClient(enforce_csrf_checks=True)
        reloaded_client.cookies["sessionid"] = session_key
        response = reloaded_client.get(reverse("accounts:me"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["first_name"], "Gustavo")

    def test_name_update_requires_authentication_even_with_valid_csrf(self):
        response = self.patch_name({"first_name": "Gustavo"})
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "not_authenticated")

    def test_name_update_requires_real_csrf_and_trusted_origin(self):
        user = self.create_user(first_name="Antes")
        self.login()
        data = {"first_name": "Depois"}
        missing = self.client.patch(reverse("accounts:me"), data, format="json")
        invalid = self.client.patch(reverse("accounts:me"), data, format="json", HTTP_X_CSRFTOKEN="x" * 64)
        origin = self.client.patch(
            reverse("accounts:me"), data, format="json", HTTP_X_CSRFTOKEN=self.token(),
            HTTP_ORIGIN="https://origem-nao-permitida.example",
        )
        for response in (missing, invalid, origin):
            self.assertEqual(response.status_code, 403)
            self.assertEqual(response.json()["code"], "csrf_failed")
        user.refresh_from_db()
        self.assertEqual(user.first_name, "Antes")

    def test_name_update_rejects_missing_blank_null_and_long_names(self):
        user = self.create_user(first_name="Antes")
        self.login()
        for data in ({}, {"first_name": ""}, {"first_name": "   "}, {"first_name": None}, {"first_name": "G" * 151}):
            with self.subTest(data=data):
                response = self.patch_name(data)
                self.assertEqual(response.status_code, 400)
                self.assertIn("first_name", response.json())
                user.refresh_from_db()
                self.assertEqual(user.first_name, "Antes")

    def test_name_update_preserves_punctuation_and_accepts_length_limit(self):
        user = self.create_user()
        self.login()
        for name in ("Ana-María  d’Ávila O'Connor", "Á" * 150):
            response = self.patch_name({"first_name": f"  {name}  "})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["user"]["first_name"], name)
            user.refresh_from_db()
            self.assertEqual(user.first_name, name)

    def test_name_update_rejects_other_user_ids_and_all_other_fields(self):
        user = self.create_user(first_name="Minha conta")
        other = self.create_user(email="outra@example.com", first_name="Outra conta")
        original_password = user.password
        self.login()
        forbidden = {
            "id": other.pk, "user_id": other.pk, "email": other.email,
            "password": "Uma-outra-senha_876!", "is_staff": True,
            "is_superuser": True, "is_active": False, "groups": [], "user_permissions": [],
        }
        for key, value in forbidden.items():
            with self.subTest(field=key):
                response = self.patch_name({"first_name": "Tentativa", key: value})
                self.assertEqual(response.status_code, 400)
        user.refresh_from_db()
        other.refresh_from_db()
        self.assertEqual(user.first_name, "Minha conta")
        self.assertEqual(user.email, "pessoa@example.com")
        self.assertEqual(user.password, original_password)
        self.assertTrue(user.is_active)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertEqual(other.first_name, "Outra conta")

    def test_name_update_only_changes_current_user(self):
        user = self.create_user()
        other = self.create_user(email="outra@example.com", first_name="Outra pessoa")
        self.login()
        response = self.patch_name({"first_name": "Gustavo"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["id"], user.pk)
        other.refresh_from_db()
        self.assertEqual(other.first_name, "Outra pessoa")
