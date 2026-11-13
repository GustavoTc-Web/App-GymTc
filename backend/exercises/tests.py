from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from rest_framework.pagination import PageNumberPagination
from rest_framework.test import APIClient

from accounts.models import User

from .models import Exercise
from .views import ExerciseListView


class ExerciseCatalogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(email="catalogo@example.com", password="Senha-de-teste_987!")
        cls.incline = Exercise.objects.create(name="Supino inclinado", muscle_group="chest", equipment="dumbbell")
        cls.bench = Exercise.objects.create(name="Supino reto", muscle_group="chest", equipment="barbell")
        cls.row = Exercise.objects.create(name="Remada unilateral", muscle_group="back", equipment="dumbbell")
        cls.extension = Exercise.objects.create(name="Extensão de joelhos", muscle_group="quadriceps", equipment="machine")
        cls.inactive = Exercise.objects.create(name="Supino desativado", muscle_group="chest", equipment="dumbbell", is_active=False)

    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.force_login(self.user)

    def listing(self, **params):
        return self.client.get(reverse("exercise-list"), params)

    def ids(self, response):
        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(response.json(), list)
        return {item["id"] for item in response.json()}

    def test_common_authenticated_user_can_list_catalog(self):
        self.assertFalse(self.user.is_staff)
        self.assertFalse(self.user.is_superuser)
        self.assertEqual(self.ids(self.listing()), {self.incline.pk, self.bench.pk, self.row.pk, self.extension.pk})

    def test_anonymous_cannot_access_catalog_or_metadata(self):
        anonymous = APIClient(enforce_csrf_checks=True)
        for name in ("exercise-list", "exercise-metadata"):
            with self.subTest(endpoint=name):
                response = anonymous.get(reverse(name))
                self.assertEqual(response.status_code, 403)
                self.assertEqual(response.json()["code"], "not_authenticated")

    def test_inactive_exercise_stays_hidden_even_if_requested(self):
        self.assertNotIn(self.inactive.pk, self.ids(self.listing(is_active="false")))
        self.assertEqual(self.listing(search="Supino desativado").json(), [])

    def test_search_is_case_insensitive_and_trims_outer_spaces(self):
        self.assertEqual(self.ids(self.listing(search="  SUPINO  ")), {self.incline.pk, self.bench.pk})

    def test_filter_by_muscle_group_code(self):
        self.assertEqual(self.ids(self.listing(muscle_group="chest")), {self.incline.pk, self.bench.pk})

    def test_filter_by_equipment_code(self):
        self.assertEqual(self.ids(self.listing(equipment="dumbbell")), {self.incline.pk, self.row.pk})

    def test_search_and_both_filters_are_combined_with_and(self):
        self.assertEqual(self.ids(self.listing(search="supino", muscle_group="chest", equipment="barbell")), {self.bench.pk})
        self.assertEqual(self.listing(search="supino", muscle_group="back", equipment="dumbbell").json(), [])

    def test_clearing_filters_returns_all_active_exercises(self):
        self.assertEqual(len(self.listing(search="supino", equipment="barbell").json()), 1)
        self.assertEqual(len(self.listing(search="", muscle_group="", equipment="").json()), 4)

    def test_no_result_and_empty_catalog_are_empty_lists(self):
        self.assertEqual(self.listing(search="nome-sem-correspondencia").json(), [])
        Exercise.objects.update(is_active=False)  # Somente fixtures do banco de teste.
        self.assertEqual(self.listing().json(), [])

    def test_invalid_codes_and_labels_as_values_are_rejected(self):
        for params in ({"muscle_group": "Peito"}, {"equipment": "Halteres"}, {"equipment": "inexistente"}):
            with self.subTest(params=params):
                response = self.listing(**params)
                self.assertEqual(response.status_code, 400)
                self.assertIn(next(iter(params)), response.json())

    def test_response_keeps_manual_serializer_contract_and_portuguese_labels(self):
        response = self.listing(muscle_group="quadriceps")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [{
            "id": self.extension.pk,
            "name": "Extensão de joelhos",
            "muscle_group": "quadriceps",
            "muscle_group_label": "Quadríceps",
            "equipment": "machine",
            "equipment_label": "Máquina",
            "has_demonstration": False,
        }])

    def test_metadata_comes_from_all_model_choices(self):
        response = self.client.get(reverse("exercise-metadata"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(set(data), {"muscle_groups", "equipment", "muscle_group_sections"})
        self.assertEqual({(option["value"], option["label"]) for option in data["muscle_groups"]}, set(Exercise.MuscleGroup.choices))
        self.assertEqual({(option["value"], option["label"]) for option in data["equipment"]}, set(Exercise.Equipment.choices))
        self.assertIn({"value": "chest", "label": "Peito"}, data["muscle_groups"])
        self.assertIn({"value": "dumbbell", "label": "Halteres"}, data["equipment"])
        for option in data["muscle_groups"] + data["equipment"]:
            self.assertEqual(set(option), {"value", "label"})

    def test_authenticated_writes_are_rejected_even_with_valid_csrf(self):
        token = self.client.get(reverse("accounts:csrf")).json()["csrfToken"]
        before = list(Exercise.objects.values())
        for name in ("exercise-list", "exercise-metadata"):
            for method in ("post", "put", "patch", "delete"):
                with self.subTest(endpoint=name, method=method):
                    response = getattr(self.client, method)(
                        reverse(name), {"name": "Não deve salvar"}, format="json", HTTP_X_CSRFTOKEN=token,
                    )
                    self.assertEqual(response.status_code, 405)
        self.assertEqual(list(Exercise.objects.values()), before)

    def test_filters_run_before_pagination_when_enabled(self):
        # A API real não é paginada. Esta paginação existe apenas neste teste.
        class OneItemPagination(PageNumberPagination):
            page_size = 1

        with patch.object(ExerciseListView, "pagination_class", OneItemPagination):
            response = self.listing(muscle_group="chest")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["count"], 2)
            self.assertEqual(len(response.json()["results"]), 1)
            response = self.listing(search="supino", muscle_group="chest", equipment="barbell")
            self.assertEqual(response.json()["count"], 1)
            self.assertEqual(response.json()["results"][0]["id"], self.bench.pk)
