import json
import re
from unittest.mock import patch
from urllib.error import URLError

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient


@override_settings(
    EMAIL_BACKEND="config.brevo.BrevoEmailBackend",
    BREVO_API_KEY="fake-test-key",
    DEFAULT_FROM_EMAIL="Iron Book <beta@example.test>",
    APP_PUBLIC_ORIGIN="https://iron-book.example.test",
)
class BrevoPasswordResetTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_user(email="member@example.test", password="Original-98!senha")
        self.client = APIClient(enforce_csrf_checks=True)
        self.csrf = self.client.get(reverse("accounts:csrf")).json()["csrfToken"]

    def post(self, name, body):
        return self.client.post(reverse(f"accounts:{name}"), body, format="json", HTTP_X_CSRFTOKEN=self.csrf)

    @patch("config.brevo.urlopen")
    def test_https_payload_uses_public_origin_and_token_works_once(self, open_url):
        self.assertEqual(self.client.get(reverse("accounts:password-reset")).json(), {"available": True})
        open_url.return_value.__enter__.return_value.status = 201
        response = self.post("password-reset", {"email": self.user.email})
        self.assertEqual(response.status_code, 200)
        request = open_url.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.brevo.com/v3/smtp/email")
        self.assertEqual(request.get_header("Api-key"), "fake-test-key")
        payload = json.loads(request.data)
        self.assertEqual(payload["to"], [{"email": self.user.email}])
        self.assertEqual(payload["sender"]["email"], "beta@example.test")
        match = re.search(r"https://iron-book\.example\.test/#/redefinir-senha/([^/\s]+)/([^\s]+)", payload["textContent"])
        self.assertIsNotNone(match)
        uid, token = match.groups()
        self.assertNotIn(token, response.content.decode())
        body = {"uid": uid, "token": token, "new_password": "Nova-71!senha-Forte", "new_password_confirmation": "Nova-71!senha-Forte"}
        self.assertEqual(self.post("password-confirm", body).status_code, 200)
        self.assertEqual(self.post("password-confirm", body).status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(body["new_password"]))

    @patch("config.brevo.urlopen", side_effect=URLError("detalhe interno do provedor"))
    def test_failure_keeps_same_response_as_unknown_email(self, open_url):
        existing = self.post("password-reset", {"email": self.user.email})
        missing = self.post("password-reset", {"email": "absent@example.test"})
        self.assertEqual(existing.status_code, 200)
        self.assertEqual(existing.json(), missing.json())
        open_url.assert_called_once()

    @override_settings(PASSWORD_RESET_EMAIL_ENABLED=False)
    @patch("config.brevo.urlopen")
    def test_disabled_reports_unavailable_without_sending_or_revealing_accounts(self, open_url):
        url = reverse("accounts:password-reset")
        notice = "Recuperação de senha por e-mail temporariamente indisponível"
        for _ in range(6):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {"available": False, "detail": notice})
        self.assertEqual(self.client.post(url, {"email": self.user.email}, format="json").status_code, 403)
        for address in (self.user.email, "absent@example.test"):
            response = self.post("password-reset", {"email": address})
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json(), {"detail": notice, "code": "password_reset_email_unavailable"})
        open_url.assert_not_called()
