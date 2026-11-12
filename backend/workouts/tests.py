from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from rest_framework.test import APIClient

from exercises.models import Exercise
from .models import Workout, WorkoutExercise


class WorkoutAPITests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(email="fichas@example.com", password="Uma-senha_876!", first_name="Ana")
        cls.other = get_user_model().objects.create_user(email="outra@example.com", password="Outra-senha_876!")
        cls.exercise = Exercise.objects.create(name="Supino", muscle_group="chest", equipment="barbell")
        cls.second = Exercise.objects.create(name="Remada", muscle_group="back", equipment="cable")
        cls.inactive = Exercise.objects.create(name="Legado", muscle_group="back", equipment="machine", is_active=False)
        cls.workout = Workout.objects.create(owner=cls.user, name="Treino A", description="Original")
        cls.item = WorkoutExercise.objects.create(workout=cls.workout, exercise=cls.exercise, position=1, sets=3, repetitions_min=8, repetitions_max=12)
        cls.foreign = Workout.objects.create(owner=cls.other, name="Privado")
        cls.foreign_item = WorkoutExercise.objects.create(workout=cls.foreign, exercise=cls.second, position=1, sets=2, repetitions_min=6, repetitions_max=10)

    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.force_login(self.user)
        self.url = reverse("workouts:list")
        self.detail = reverse("workouts:detail", args=[self.workout.pk])

    def write(self, method, data, url=None, client=None):
        client = client or self.client
        token = client.get(reverse("accounts:csrf")).json()["csrfToken"]
        return getattr(client, method)(url or self.url, data, format="json", HTTP_X_CSRFTOKEN=token)

    def item_data(self, **changes):
        data = {"exercise_id": self.exercise.pk, "position": 1, "sets": 3, "repetitions_min": 8, "repetitions_max": 12}
        data.update(changes)
        return data

    def payload(self, **changes):
        data = {"name": "  Novo treino  ", "description": "Descrição", "items": [self.item_data()]}
        data.update(changes)
        return data

    def test_create_and_retrieve_with_session_and_owner_from_server(self):
        response = self.write("post", self.payload())
        self.assertEqual(response.status_code, 201, response.data)
        result = response.json()
        workout = Workout.objects.get(pk=result["id"])
        self.assertEqual(workout.owner, self.user)
        self.assertEqual(workout.name, "Novo treino")
        self.assertTrue(result["is_active"])
        self.assertEqual(result["items"][0]["exercise"]["muscle_group_label"], "Peito")
        self.assertEqual(result["items"][0]["exercise"]["equipment_label"], "Barra")
        self.assertTrue(result["items"][0]["exercise"]["is_active"])
        self.assertEqual(set(result), {"id", "name", "description", "is_active", "created_at", "updated_at", "items"})
        self.assertEqual(self.client.get(reverse("workouts:detail", args=[workout.pk])).json(), result)
        self.assertIn("no-store", response["Cache-Control"])

    def test_create_empty_workout_and_optional_description(self):
        for payload in ({"name": "Vazia"}, {"name": "Vazia", "items": []}):
            response = self.write("post", payload)
            self.assertEqual(response.status_code, 201)
            self.assertEqual(response.json()["items"], [])
            self.assertEqual(response.json()["description"], "")

    def test_same_exercise_can_appear_twice(self):
        response = self.write("post", self.payload(items=[self.item_data(), self.item_data(position=2)]))
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(response.json()["items"]), 2)

    def test_invalid_names_and_size(self):
        for value in ("", " \t\n ", None, "a" * 101):
            with self.subTest(value=value):
                self.assertEqual(self.write("post", self.payload(name=value)).status_code, 400)
        self.assertEqual(self.write("post", self.payload(name="a" * 100)).status_code, 201)

    def test_invalid_numeric_fields(self):
        for field in ("position", "sets", "repetitions_min", "repetitions_max"):
            for value in (0, -1, 1.5, True, None, "abc", 2147483648):
                with self.subTest(field=field, value=value):
                    data = self.payload(items=[self.item_data(**{field: value})])
                    self.assertEqual(self.write("post", data).status_code, 400)

    def test_maximum_repetitions_must_not_be_below_minimum(self):
        response = self.write("post", self.payload(items=[self.item_data(repetitions_max=7)]))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.write("post", self.payload(items=[self.item_data(repetitions_max=8)])).status_code, 201)

    def test_duplicate_positions_rejected(self):
        response = self.write("post", self.payload(items=[self.item_data(), self.item_data()]))
        self.assertEqual(response.status_code, 400)

    def test_update_removes_items_and_preserves_ids_and_owner(self):
        response = self.write("put", self.payload(items=[self.item_data(id=self.item.pk, sets=4)]), self.detail)
        self.assertEqual(response.status_code, 200, response.data)
        self.item.refresh_from_db()
        self.workout.refresh_from_db()
        self.assertEqual(self.item.sets, 4)
        self.assertEqual(self.item.pk, response.json()["items"][0]["id"])
        self.assertEqual(self.workout.owner, self.user)
        self.assertEqual(self.write("put", self.payload(items=[]), self.detail).status_code, 200)
        self.assertFalse(self.workout.items.exists())

    def test_update_requires_explicit_full_items_list(self):
        self.assertEqual(self.write("put", {"name": "Incompleta"}, self.detail).status_code, 400)
        self.assertTrue(self.workout.items.exists())

    def test_reorder_existing_items_by_swapping_positions(self):
        second = WorkoutExercise.objects.create(workout=self.workout, exercise=self.second, position=2, sets=2, repetitions_min=6, repetitions_max=10)
        response = self.write("put", self.payload(items=[
            self.item_data(id=self.item.pk, position=2), self.item_data(id=second.pk, exercise_id=self.second.pk, position=1),
        ]), self.detail)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual([item["id"] for item in response.json()["items"]], [second.pk, self.item.pk])

    def test_archive_list_and_reactivate_preserve_items(self):
        for active in (False, True):
            response = self.write("patch", {"is_active": active}, self.detail)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["is_active"], active)
            self.assertEqual(response.json()["items"][0]["id"], self.item.pk)
            self.assertEqual(len(self.client.get(self.url).json()), int(active))
            self.assertEqual(len(self.client.get(self.url, {"status": "archived"}).json()), int(not active))
            self.assertEqual(len(self.client.get(self.url, {"status": "all"}).json()), 1)

    def test_edit_archived_workout_does_not_reactivate(self):
        self.write("patch", {"is_active": False}, self.detail)
        response = self.write("put", self.payload(items=[self.item_data(id=self.item.pk)]), self.detail)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["is_active"])

    def test_no_hard_delete_or_status_change_in_full_payload(self):
        self.assertEqual(self.write("delete", {}, self.detail).status_code, 405)
        self.assertEqual(self.write("put", self.payload(is_active=False), self.detail).status_code, 400)
        self.assertEqual(self.write("patch", {"is_active": False, "name": "Outro"}, self.detail).status_code, 400)
        self.assertTrue(Workout.objects.filter(pk=self.workout.pk).exists())

    def test_anonymous_reads_and_writes_rejected(self):
        client = APIClient(enforce_csrf_checks=True)
        self.assertEqual(client.get(self.url).status_code, 403)
        self.assertEqual(client.get(self.detail).status_code, 403)
        for method, data, url in (("post", self.payload(), self.url), ("put", self.payload(), self.detail), ("patch", {"is_active": False}, self.detail)):
            self.assertEqual(self.write(method, data, url, client).status_code, 403)

    def test_writes_require_real_csrf_cookie_and_header(self):
        for method, data, url in (("post", self.payload(), self.url), ("put", self.payload(), self.detail), ("patch", {"is_active": False}, self.detail)):
            with self.subTest(method=method):
                response = getattr(self.client, method)(url, data, format="json")
                self.assertEqual(response.status_code, 403)
                self.assertEqual(response.json()["code"], "csrf_failed")
        self.workout.refresh_from_db()
        self.assertEqual(self.workout.name, "Treino A")
        self.assertTrue(self.workout.is_active)
        self.assertEqual(Workout.objects.count(), 2)

    def test_invalid_csrf_origin_rejected(self):
        token = self.client.get(reverse("accounts:csrf")).json()["csrfToken"]
        response = self.client.post(self.url, self.payload(), format="json", HTTP_X_CSRFTOKEN=token, HTTP_ORIGIN="https://indevido.example")
        self.assertEqual(response.status_code, 403)

    def test_other_users_workouts_always_404(self):
        foreign_url = reverse("workouts:detail", args=[self.foreign.pk])
        self.assertEqual([entry["id"] for entry in self.client.get(self.url).json()], [self.workout.pk])
        self.assertEqual(self.client.get(foreign_url).status_code, 404)
        self.assertEqual(self.write("put", self.payload(), foreign_url).status_code, 404)
        self.assertEqual(self.write("patch", {"is_active": False}, foreign_url).status_code, 404)

    def test_owner_cannot_be_supplied_or_changed(self):
        for field in ("owner", "owner_id", "user_id"):
            with self.subTest(field=field):
                payload = self.payload(**{field: self.other.pk})
                self.assertEqual(self.write("post", payload).status_code, 400)
                self.assertEqual(self.write("put", payload, self.detail).status_code, 400)
        self.workout.refresh_from_db()
        self.assertEqual(self.workout.owner, self.user)

    def test_item_ids_from_another_user_or_same_users_other_workout_rejected(self):
        same_owner = Workout.objects.create(owner=self.user, name="Outra ficha")
        same_owner_item = WorkoutExercise.objects.create(workout=same_owner, exercise=self.exercise, position=1, sets=3, repetitions_min=8, repetitions_max=12)
        for pk in (self.foreign_item.pk, same_owner_item.pk, 999999):
            response = self.write("put", self.payload(items=[self.item_data(id=pk)]), self.detail)
            self.assertEqual(response.status_code, 400)
        self.item.refresh_from_db()
        self.assertEqual(self.item.workout, self.workout)

    def test_create_cannot_reuse_item_id_and_duplicate_ids_rejected(self):
        self.assertEqual(self.write("post", self.payload(items=[self.item_data(id=self.item.pk)])).status_code, 400)
        self.assertEqual(self.write("put", self.payload(items=[self.item_data(id=self.item.pk), self.item_data(id=self.item.pk, position=2)]), self.detail).status_code, 400)

    def test_nested_parent_and_catalog_writes_are_rejected(self):
        for changes in ({"workout": self.foreign.pk}, {"owner": self.other.pk}, {"exercise": {"name": "Alterar catálogo"}}, {"name": "Não"}):
            self.assertEqual(self.write("post", self.payload(items=[self.item_data(**changes)])).status_code, 400)
        self.exercise.refresh_from_db()
        self.assertEqual(self.exercise.name, "Supino")

    def test_new_inactive_or_unknown_exercises_rejected(self):
        for pk in (self.inactive.pk, 999999):
            self.assertEqual(self.write("post", self.payload(items=[self.item_data(exercise_id=pk)])).status_code, 400)

    def test_existing_inactive_item_visible_and_editable_but_not_duplicable(self):
        self.exercise.is_active = False
        self.exercise.save()
        result = self.client.get(self.detail).json()
        self.assertFalse(result["items"][0]["exercise"]["is_active"])
        response = self.write("put", self.payload(items=[self.item_data(id=self.item.pk, sets=4)]), self.detail)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(response.json()["items"][0]["exercise"]["is_active"])
        self.assertEqual(self.write("put", self.payload(items=[self.item_data(id=self.item.pk), self.item_data(position=2)]), self.detail).status_code, 400)
        self.assertEqual(self.write("put", self.payload(items=[self.item_data(id=self.item.pk, exercise_id=self.inactive.pk)]), self.detail).status_code, 400)
        self.assertEqual(self.write("put", self.payload(items=[]), self.detail).status_code, 200)

    def test_deleting_catalog_exercise_in_use_is_protected(self):
        with self.assertRaises(ProtectedError):
            self.exercise.delete()
        self.assertTrue(self.workout.items.filter(pk=self.item.pk).exists())

    def test_validation_failure_does_not_partially_modify_workout(self):
        response = self.write("put", self.payload(items=[self.item_data(id=self.item.pk, sets=4), self.item_data(position=2, exercise_id=self.inactive.pk)]), self.detail)
        self.assertEqual(response.status_code, 400)
        self.workout.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(self.workout.name, "Treino A")
        self.assertEqual(self.item.sets, 3)

    def test_database_failure_rolls_back_created_parent_and_items(self):
        original = WorkoutExercise.save
        calls = 0

        def fail_second(instance, *args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise IntegrityError("Falha simulada somente no banco de teste")
            return original(instance, *args, **kwargs)

        with patch.object(WorkoutExercise, "save", fail_second):
            response = self.write("post", self.payload(items=[self.item_data(), self.item_data(position=2)]))
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("Falha simulada", str(response.data))
        self.assertEqual(Workout.objects.count(), 2)
        self.assertEqual(WorkoutExercise.objects.count(), 2)

    def test_database_failure_rolls_back_deleted_items_parent_and_reorder(self):
        second = WorkoutExercise.objects.create(workout=self.workout, exercise=self.second, position=2, sets=2, repetitions_min=6, repetitions_max=10)
        with patch.object(WorkoutExercise, "save", side_effect=IntegrityError("falha")):
            response = self.write("put", self.payload(items=[self.item_data(id=second.pk, position=1)]), self.detail)
        self.assertEqual(response.status_code, 500)
        self.workout.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(self.workout.name, "Treino A")
        self.assertEqual(self.workout.description, "Original")
        self.assertEqual(second.position, 2)
        self.assertEqual(self.workout.items.count(), 2)

    def test_loading_many_workouts_uses_two_data_queries(self):
        # Query count só da camada de dados: sessão e autenticação ficam fora.
        from .views import own_workouts
        Workout.objects.create(owner=self.user, name="Vazia")
        with self.assertNumQueries(2):
            from .serializers import WorkoutSerializer
            data = WorkoutSerializer(own_workouts(self.user), many=True).data
            self.assertEqual(len(data), 2)

    def test_invalid_status_rejected(self):
        self.assertEqual(self.client.get(self.url, {"status": "unknown"}).status_code, 400)

    def test_complete_flow_uses_real_login_catalog_and_logout(self):
        cache.clear()
        client = APIClient(enforce_csrf_checks=True)
        login = self.write("post", {"email": "fichas@example.com", "password": "Uma-senha_876!"}, reverse("accounts:login"), client)
        self.assertEqual(login.status_code, 200)
        self.assertEqual(client.get(reverse("accounts:me")).json()["user"]["first_name"], "Ana")
        catalog = client.get(reverse("exercise-list"), {"search": "supino", "muscle_group": "chest", "equipment": "barbell"})
        self.assertEqual([item["id"] for item in catalog.json()], [self.exercise.pk])
        self.assertIn({"value": "chest", "label": "Peito"}, client.get(reverse("exercise-metadata")).json()["muscle_groups"])
        created = self.write("post", self.payload(), self.url, client)
        self.assertEqual(created.status_code, 201)
        url = reverse("workouts:detail", args=[created.json()["id"]])
        data = self.payload(items=[self.item_data(id=created.json()["items"][0]["id"], sets=5)])
        self.assertEqual(self.write("put", data, url, client).status_code, 200)
        self.assertEqual(self.write("patch", {"is_active": False}, url, client).status_code, 200)
        self.assertEqual(self.write("patch", {"is_active": True}, url, client).status_code, 200)
        self.assertEqual(self.write("post", {}, reverse("accounts:logout"), client).status_code, 200)
        self.assertEqual(client.get(url).status_code, 403)


class WorkoutDatabaseTests(TransactionTestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(email="constraints@example.com")
        self.exercise = Exercise.objects.create(name="Supino", muscle_group="chest", equipment="barbell")
        self.workout = Workout.objects.create(owner=self.user, name="Ficha")

    def item(self, **changes):
        data = dict(workout=self.workout, exercise=self.exercise, position=1, sets=3, repetitions_min=8, repetitions_max=12)
        data.update(changes)
        return WorkoutExercise.objects.create(**data)

    def test_database_rejects_invalid_numbers_and_range(self):
        for changes in ({"position": 0}, {"sets": 0}, {"repetitions_min": 0}, {"repetitions_max": 0}, {"repetitions_max": 7}):
            with self.subTest(changes=changes), self.assertRaises(IntegrityError), transaction.atomic():
                self.item(**changes)

    def test_database_name_and_model_validation(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Workout.objects.create(owner=self.user, name="  \t\n")
        with self.assertRaises(ValidationError):
            Workout(owner=self.user, name="  ").full_clean()
        with self.assertRaises(ValidationError):
            WorkoutExercise(workout=self.workout, exercise=self.exercise, position=0, sets=1, repetitions_min=8, repetitions_max=7).full_clean()

    def test_deferrable_unique_constraint_checks_commit_and_allows_swap(self):
        first = self.item()
        second = self.item(position=2)
        with transaction.atomic():
            first.position = 2
            first.save()
            second.position = 1
            second.save()
        self.assertEqual(list(self.workout.items.values_list("id", flat=True)), [second.pk, first.pk])
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.item(position=1)
        self.assertEqual(self.workout.items.count(), 2)
