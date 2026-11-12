from django.contrib.auth import authenticate
from django.db import IntegrityError, transaction
from django.test import TestCase

from .models import User


class UserTests(TestCase):
    def test_email_is_identifier_and_password_is_hashed(self):
        user = User.objects.create_user("  Pessoa@EXAMPLE.COM  ", "Senha-de-teste-987!")
        self.assertEqual(user.email, "pessoa@example.com")
        self.assertTrue(user.check_password("Senha-de-teste-987!"))
        self.assertNotEqual(user.password, "Senha-de-teste-987!")
        self.assertEqual(
            authenticate(username="PESSOA@example.com", password="Senha-de-teste-987!"),
            user,
        )

    def test_email_is_required(self):
        for email in ("", "   ", None):
            with self.subTest(email=email), self.assertRaises(ValueError):
                User.objects.create_user(email)

    def test_database_rejects_duplicate_email_even_with_different_case(self):
        User.objects.create_user("pessoa@example.com")
        # update() ignora save(); a restrição deve proteger também esse caminho.
        other = User.objects.create_user("outra@example.com")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.filter(pk=other.pk).update(email="PESSOA@example.com")

    def test_create_superuser(self):
        user = User.objects.create_superuser("admin@example.com", "Senha-de-teste-987!")
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)

    def test_superuser_cannot_disable_required_permissions(self):
        for field in ("is_staff", "is_superuser"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                User.objects.create_superuser("admin@example.com", **{field: False})

    def test_admin_can_create_user_without_username(self):
        admin = User.objects.create_superuser("admin@example.com", "Senha-de-teste-987!")
        self.client.force_login(admin)
        self.assertEqual(self.client.get("/admin/accounts/user/add/").status_code, 200)
        response = self.client.post(
            "/admin/accounts/user/add/",
            {
                "email": "nova@example.com",
                "password1": "Senha-de-teste-654!",
                "password2": "Senha-de-teste-654!",
                "_save": "Salvar",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.get(email="nova@example.com").check_password("Senha-de-teste-654!"))
