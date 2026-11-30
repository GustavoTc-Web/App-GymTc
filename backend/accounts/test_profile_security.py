from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
import re
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import close_old_connections
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from PIL import Image
from rest_framework.test import APIClient

from .models import User


class ProfileSecurityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(email="profile@example.com", password="Original_9469!", first_name="Ágata")
        cls.other = User.objects.create_user(email="other-profile@example.com", password="Original_9470!")

    def setUp(self):
        cache.clear()
        self.temp = TemporaryDirectory()
        self.settings_override = override_settings(MEDIA_ROOT=self.temp.name, APP_PUBLIC_ORIGIN="http://localhost:5173", EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
        self.settings_override.enable()
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(self.settings_override.disable)
        self.client = self.client_for(self.user)

    def client_for(self, user=None):
        client = APIClient(enforce_csrf_checks=True)
        if user:
            client.force_login(user)
        return client

    def write(self, name, data, method="post", client=None, multipart=False):
        client = client or self.client
        token = client.get(reverse("accounts:csrf")).json()["csrfToken"]
        return getattr(client, method)(reverse(f"accounts:{name}"), data, format="multipart" if multipart else "json", HTTP_X_CSRFTOKEN=token)

    def photo(self, format="PNG", size=(24, 32)):
        output = BytesIO()
        Image.new("RGB", size, color="blue").save(output, format=format)
        return SimpleUploadedFile(f"pessoal.{format.lower()}", output.getvalue(), content_type=f"image/{format.lower()}")

    def reset_data(self, user=None):
        user = user or User.objects.get(pk=self.user.pk)
        return {"uid": urlsafe_base64_encode(force_bytes(user.pk)), "token": default_token_generator.make_token(user), "new_password": "Nova_forte_8452!", "new_password_confirmation": "Nova_forte_8452!"}

    def test_photo_upload_private_file_metadata_and_reload(self):
        result = self.write("photo-update", {"photo": self.photo(size=(800, 600))}, multipart=True)
        self.assertEqual(result.status_code, 200, result.data)
        user = User.objects.get(pk=self.user.pk)
        self.assertTrue(user.photo.name.startswith("avatars/"))
        self.assertNotIn("pessoal", user.photo.name)
        url = result.data["user"]["photo_url"]
        self.assertEqual(self.client.get(reverse("accounts:me")).data["user"]["photo_url"], url)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        image = Image.open(BytesIO(b"".join(response.streaming_content)))
        self.assertEqual((image.format, image.size), ("JPEG", (512, 384)))
        self.assertFalse(image.getexif())
        self.assertEqual(self.client_for(self.other).get(url).status_code, 404)
        self.assertEqual(self.client_for().get(url).status_code, 403)
        self.assertEqual(self.client.get("/media/" + user.photo.name).status_code, 404)

    def test_photo_replace_remove_and_old_file_unavailable(self):
        with self.captureOnCommitCallbacks(execute=True):
            first = self.write("photo-update", {"photo": self.photo()}, multipart=True)
        user = User.objects.get(pk=self.user.pk)
        old_path = user.photo.path
        from pathlib import Path
        self.assertTrue(Path(old_path).exists())
        with self.captureOnCommitCallbacks(execute=True):
            second = self.write("photo-update", {"photo": self.photo("WEBP")}, multipart=True)
        self.assertFalse(Path(old_path).exists())
        self.assertNotEqual(first.data["user"]["photo_url"], second.data["user"]["photo_url"])
        self.assertEqual(self.client.get(first.data["user"]["photo_url"]).status_code, 404)
        with self.captureOnCommitCallbacks(execute=True):
            result = self.write("photo-update", {}, method="delete")
        self.assertIsNone(result.data["user"]["photo_url"])
        self.assertEqual(self.client.get(second.data["user"]["photo_url"]).status_code, 404)
        self.assertFalse(list(Path(self.temp.name).rglob("*.jpg")))

    def test_bad_photo_content_format_size_dimensions_and_extra_fields(self):
        invalid = [SimpleUploadedFile("foto.jpg", b"not an image", content_type="image/jpeg"), self.photo("GIF"), SimpleUploadedFile("foto.png", b"x" * (3 * 1024 * 1024 + 1)), self.photo(size=(4097, 1))]
        for photo in invalid:
            self.assertEqual(self.write("photo-update", {"photo": photo}, multipart=True).status_code, 400)
        self.assertEqual(self.write("photo-update", {"photo": self.photo(), "id": self.other.pk}, multipart=True).status_code, 400)
        self.assertEqual(self.write("photo-update", {"id": self.other.pk}, method="delete").status_code, 400)
        self.assertFalse(User.objects.get(pk=self.user.pk).photo)

    def test_photo_and_security_require_auth_and_csrf_including_anonymous_reset(self):
        for name in ["password-change", "password-reset", "password-confirm"]:
            for client in [self.client, self.client_for()]:
                self.assertEqual(client.post(reverse(f"accounts:{name}"), {}, format="json").status_code, 403)
        self.assertEqual(self.client.post(reverse("accounts:photo-update"), {"photo": self.photo()}, format="multipart").status_code, 403)
        self.assertEqual(self.client.delete(reverse("accounts:photo-update")).status_code, 403)
        self.assertEqual(self.write("photo-update", {"photo": self.photo()}, multipart=True, client=self.client_for()).status_code, 403)
        self.assertEqual(self.write("password-change", {}, client=self.client_for()).status_code, 403)

    def test_corrupt_png_checksum_is_validation_error_without_changing_photo(self):
        raw = bytearray(self.photo().read())
        start = raw.index(b"IDAT")
        length = int.from_bytes(raw[start-4:start], "big")
        raw[start+4+length] ^= 1
        response = self.write("photo-update", {"photo": SimpleUploadedFile("checksum.png", bytes(raw), content_type="image/png")}, multipart=True)
        self.assertEqual(response.status_code, 400)
        self.assertIn("photo", response.data)
        self.assertFalse(User.objects.get(pk=self.user.pk).photo)

    def test_change_password_keeps_current_session_invalidates_other_session(self):
        other_session = self.client_for(self.user)
        result = self.write("password-change", {"current_password": "Original_9469!", "new_password": "Alterada_7293!", "new_password_confirmation": "Alterada_7293!"})
        self.assertEqual(result.status_code, 200, result.data)
        self.assertTrue(User.objects.get(pk=self.user.pk).check_password("Alterada_7293!"))
        self.assertEqual(self.client.get(reverse("accounts:me")).status_code, 200)
        self.assertEqual(other_session.get(reverse("accounts:me")).status_code, 403)
        self.assertEqual(User.objects.get(pk=self.other.pk).password, self.other.password)

    def test_change_password_validates_current_confirmation_strength_and_payload(self):
        base = {"current_password": "Original_9469!", "new_password": "Alterada_7293!", "new_password_confirmation": "Alterada_7293!"}
        for changes in [{"current_password": "errada"}, {"new_password_confirmation": "diferente"}, {"new_password": "123", "new_password_confirmation": "123"}, {"owner": self.other.pk}]:
            self.assertEqual(self.write("password-change", {**base, **changes}).status_code, 400)
        self.assertTrue(User.objects.get(pk=self.user.pk).check_password("Original_9469!"))

    def test_reset_request_same_response_no_token_and_local_email_link(self):
        anonymous = self.client_for()
        known = self.write("password-reset", {"email": self.user.email.upper()}, client=anonymous)
        unknown = self.write("password-reset", {"email": "unknown@example.com"}, client=anonymous)
        self.assertEqual(known.status_code, 200)
        self.assertEqual(known.data, unknown.data)
        self.assertEqual(set(known.data), {"detail"})
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("http://localhost:5173/#/redefinir-senha/", mail.outbox[0].body)
        link = re.search(r"/#/redefinir-senha/([^/\s]+)/([^\s]+)", mail.outbox[0].body)
        self.assertTrue(default_token_generator.check_token(User.objects.get(pk=self.user.pk), link[2]))
        self.assertNotIn(link[2], str(known.data))

    def test_inactive_and_unusable_accounts_receive_no_email(self):
        self.user.is_active = False; self.user.save()
        self.other.set_unusable_password(); self.other.save()
        for user in [self.user, self.other]:
            self.assertEqual(self.write("password-reset", {"email": user.email}, client=self.client_for()).status_code, 200)
        self.assertEqual(len(mail.outbox), 0)

    def test_captured_email_link_uses_frontend_origin_and_can_be_used_once(self):
        origin = "http://192.0.2.20:5173"
        sender = "Iron Book <recovery@example.test>"
        anonymous = self.client_for()
        with override_settings(APP_PUBLIC_ORIGIN=origin, DEFAULT_FROM_EMAIL=sender):
            response = self.write("password-reset", {"email": self.user.email}, client=anonymous)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.from_email, sender)
        self.assertEqual(email.to, [self.user.email])
        link = re.search(re.escape(origin) + r"/#/redefinir-senha/([^/\s]+)/([^\s]+)", email.body)
        self.assertIsNotNone(link)
        self.assertNotIn(link[2], str(response.data))
        password = "Nova_forte_8452!"
        payload = {"uid": link[1], "token": link[2], "new_password": password, "new_password_confirmation": password}
        self.assertEqual(self.write("password-confirm", payload, client=anonymous).status_code, 200)
        self.assertEqual(self.write("password-confirm", payload, client=anonymous).status_code, 400)
        self.assertTrue(User.objects.get(pk=self.user.pk).check_password(password))

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.console.EmailBackend")
    def test_console_backend_provides_real_local_reset_link_without_network(self):
        from io import StringIO
        output = StringIO()
        with patch("sys.stdout", output):
            result = self.write("password-reset", {"email": self.user.email}, client=self.client_for())
        self.assertEqual(result.status_code, 200)
        self.assertIn("http://localhost:5173/#/redefinir-senha/", output.getvalue())
        self.assertNotIn("redefinir-senha/", str(result.data))

    def test_reset_token_single_use_and_invalidates_sessions_no_auto_login(self):
        another_session = self.client_for(self.user)
        data = self.reset_data()
        result = self.write("password-confirm", data, client=self.client_for())
        self.assertEqual(result.status_code, 200, result.data)
        self.assertTrue(User.objects.get(pk=self.user.pk).check_password(data["new_password"]))
        self.assertEqual(self.write("password-confirm", data, client=self.client_for()).status_code, 400)
        self.assertEqual(self.client.get(reverse("accounts:me")).status_code, 403)
        self.assertEqual(another_session.get(reverse("accounts:me")).status_code, 403)

    def test_reset_expired_invalid_and_weak_or_mismatched_password(self):
        data = self.reset_data()
        for changes in [{"token": "bad"}, {"uid": "!bad"}, {"new_password": "123", "new_password_confirmation": "123"}, {"new_password_confirmation": "different"}]:
            self.assertEqual(self.write("password-confirm", {**data, **changes}, client=self.client_for()).status_code, 400)
        with patch.object(default_token_generator, "_now", return_value=default_token_generator._now()+timedelta(hours=2)):
            self.assertEqual(self.write("password-confirm", data, client=self.client_for()).status_code, 400)
        self.assertTrue(User.objects.get(pk=self.user.pk).check_password("Original_9469!"))

    def test_reset_request_and_change_are_throttled(self):
        anonymous = self.client_for()
        for _ in range(5):
            self.assertEqual(self.write("password-reset", {"email": "unknown@example.com"}, client=anonymous).status_code, 200)
        self.assertEqual(self.write("password-reset", {"email": "unknown@example.com"}, client=anonymous).status_code, 429)


class ConcurrentResetTests(TransactionTestCase):
    def test_two_confirmations_use_the_link_only_once(self):
        user = User.objects.create_user(email="concurrent-reset@example.com", password="Original_8429!")
        data = {"uid": urlsafe_base64_encode(force_bytes(user.pk)), "token": default_token_generator.make_token(user), "new_password": "Reset_1857!", "new_password_confirmation": "Reset_1857!"}
        barrier = Barrier(2)
        cache.clear()
        def confirm():
            close_old_connections()
            try:
                client = APIClient(enforce_csrf_checks=True)
                token = client.get(reverse("accounts:csrf")).json()["csrfToken"]
                barrier.wait(timeout=10)
                return client.post(reverse("accounts:password-confirm"), data, format="json", HTTP_X_CSRFTOKEN=token).status_code
            finally:
                close_old_connections()
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(confirm) for _ in range(2)]
            self.assertEqual(sorted(future.result(timeout=20) for future in futures), [200, 400])


class PhotoMigrationTests(TransactionTestCase):
    def test_photo_migration_keeps_existing_account_password_and_name(self):
        from django.contrib.auth.hashers import make_password
        from django.db import connection
        from django.db.migrations.executor import MigrationExecutor
        executor = MigrationExecutor(connection)
        latest = executor.loader.graph.leaf_nodes()
        previous = [("accounts", "0001_initial")]
        try:
            executor.migrate(previous)
            old_user = executor.loader.project_state(previous).apps.get_model("accounts", "User")
            user = old_user.objects.create(email="legacy-photo@example.com", first_name="Antes", password=make_password("Anterior_8425!"))
            before = old_user.objects.filter(pk=user.pk).values().get()
            MigrationExecutor(connection).migrate(latest)
            current = User.objects.get(pk=user.pk)
            self.assertEqual(current.photo.name, "")
            self.assertTrue(current.check_password("Anterior_8425!"))
            self.assertEqual(old_user.objects.filter(pk=user.pk).values().get(), before)
        finally:
            MigrationExecutor(connection).migrate(latest)
