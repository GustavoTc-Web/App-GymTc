import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils.timezone import now
from rest_framework.test import APIClient

from exercises.models import Exercise
from .models import SessionExercise, SessionSet, Workout, WorkoutExercise, WorkoutSession


class WorkoutProgressTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(email="weekly@example.test")
        cls.other = get_user_model().objects.create_user(email="weekly-other@example.test")
        cls.push = Workout.objects.create(owner=cls.user, name="Push")
        cls.foreign = Workout.objects.create(owner=cls.other, name="Push")
        cls.press = Exercise.objects.create(name="Supino", muscle_group="chest", equipment="dumbbell")
        cls.variant = Exercise.objects.create(name="Supino", muscle_group="chest", equipment="barbell")
        WorkoutExercise.objects.create(workout=cls.push, exercise=cls.press, position=1, sets=3, repetitions_min=8, repetitions_max=12)

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        clock = patch("workouts.workout_progress.now", return_value=datetime(2026, 11, 18, 18, tzinfo=timezone.utc))
        clock.start()
        self.addCleanup(clock.stop)
        self.url = reverse("workouts:workout-progress", args=[self.push.pk])

    def session(self, starts, *, workout=None, status=WorkoutSession.Status.COMPLETED):
        workout = workout or self.push
        ended = status != WorkoutSession.Status.IN_PROGRESS
        session = WorkoutSession.objects.create(
            source_workout=workout, owner=workout.owner, workout_name=workout.name, start_key=uuid.uuid4(),
            status=status, ended_at=now() + timedelta(seconds=5) if ended else None,
        )
        start = datetime.fromisoformat(starts).astimezone(timezone.utc)
        WorkoutSession.objects.filter(pk=session.pk).update(started_at=start, ended_at=start + timedelta(hours=1) if ended else None)
        return session

    def series(self, session, *values, origin=None, name=None, position=1, equipment=None):
        origin = origin or self.press
        exercise = SessionExercise.objects.create(
            session=session, source_exercise=origin, exercise_name=name or origin.name,
            muscle_group="chest", muscle_group_label="Peito",
            equipment=equipment or origin.equipment, equipment_label="Equipamento no dia",
            position=position, planned_sets=len(values), repetitions_min=8, repetitions_max=12,
        )
        SessionSet.objects.bulk_create([
            SessionSet(session_exercise=exercise, position=index, load_kg=load, repetitions=reps, completed=completed)
            for index, (load, reps, completed) in enumerate(values, 1)
        ])
        return exercise

    def weeks(self, **query):
        response = self.client.get(self.url, query)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.json()["time_zone"], "America/Sao_Paulo")
        return response.json()["weeks"]

    def test_four_weeks_gaps_multiple_sessions_and_history_after_plan_edits(self):
        earliest = self.session("2026-10-26T08:00:00-03:00")
        previous = self.session("2026-11-10T08:00:00-03:00")
        current_first = self.session("2026-11-16T08:00:00-03:00")
        current_latest = self.session("2026-11-18T08:00:00-03:00")
        self.series(earliest, ("15", 8, True))
        self.series(previous, ("17.5", 8, True))
        self.series(current_first, ("18", 8, True), origin=self.variant)
        self.series(current_latest, ("999", 25, False), ("17.5", 9, True), ("20", 8, True), name="Supino no dia")
        self.series(current_latest, ("25", 10, True), position=2)
        self.session("2026-11-04T08:00:00-03:00", status=WorkoutSession.Status.CANCELLED)
        self.session("2026-11-04T08:30:00-03:00", status=WorkoutSession.Status.IN_PROGRESS)
        self.session("2026-10-25T20:00:00-03:00")
        self.session("2026-11-19T08:00:00-03:00")
        self.push.name = "Push revisada"
        self.push.is_active = False
        self.push.save()
        self.push.items.all().delete()

        with self.assertNumQueries(4):
            weeks = self.weeks()
        self.assertEqual([week["starts_on"] for week in weeks], ["2026-11-16", "2026-11-09", "2026-11-02", "2026-10-26"])
        self.assertEqual([week["is_current"] for week in weeks], [True, False, False, False])
        self.assertEqual(weeks[0]["ends_on"], "2026-11-22")
        self.assertEqual(weeks[2]["sessions"], [])
        self.assertEqual(weeks[2]["references"], [])
        self.assertEqual([session["id"] for session in weeks[0]["sessions"]], [current_latest.pk, current_first.pk])
        self.assertTrue(all(session["name"] == "Push" for session in weeks[0]["sessions"]))
        first, second = weeks[0]["references"]
        self.assertEqual((first["session_id"], first["equipment"], first["series"]["position"]), (current_latest.pk, "dumbbell", 2))
        self.assertEqual((first["improvement"], first["compared_week"]), ("repetitions", "2026-11-09"))
        self.assertEqual((second["session_id"], second["improvement"]), (current_first.pk, None))
        self.assertEqual((weeks[1]["references"][0]["improvement"], weeks[1]["references"][0]["compared_week"]), ("load", "2026-10-26"))
        all_sets = weeks[0]["sessions"][0]["exercises"][0]["sets"]
        self.assertEqual([series["completed"] for series in all_sets], [False, True, True])
        options = self.client.get(reverse("workouts:progress-workouts")).json()["workouts"]
        self.assertEqual(options, [{"id": self.push.id, "name": "Push revisada", "is_active": False}])
        self.assertEqual(len(self.weeks(weeks=12)), 12)
        self.assertEqual(self.client.get(self.url, {"weeks": "0"}).status_code, 400)

    def test_midnight_local_boundary_uses_start_even_when_session_ends_on_monday(self):
        sunday = self.session("2026-11-15T23:59:00-03:00")
        monday = self.session("2026-11-16T00:00:00-03:00")
        weeks = self.weeks()
        self.assertEqual(weeks[0]["sessions"][0]["id"], monday.pk)
        self.assertEqual(weeks[1]["sessions"][0]["id"], sunday.pk)

    def test_opposite_changes_or_equipment_changes_are_unclassified(self):
        self.series(self.session("2026-10-26T08:00:00-03:00"), ("15", 8, True))
        self.series(self.session("2026-11-03T08:00:00-03:00"), ("17", 6, True))
        self.series(self.session("2026-11-11T08:00:00-03:00"), ("15", 9, True))
        self.series(self.session("2026-11-17T08:00:00-03:00"), ("15", 11, True), equipment="barbell")
        self.assertEqual([week["references"][0]["improvement"] for week in self.weeks()], [None] * 4)

    def test_missing_exercise_sources_are_displayed_as_individual_snapshots(self):
        first = self.series(self.session("2026-11-18T08:00:00-03:00"), ("15", 8, True))
        second = self.series(self.session("2026-11-17T08:00:00-03:00"), ("12", 8, True))
        self.push.items.all().delete()
        self.press.delete()
        references = self.weeks()[0]["references"]
        self.assertEqual([row["exercise_id"] for row in references], [first.pk, second.pk])
        self.assertTrue(all(row["improvement"] is None for row in references))

    def test_private_endpoints_and_workout_scope(self):
        self.series(self.session("2026-11-18T08:00:00-03:00", workout=self.foreign), ("15", 8, True))
        same_name = Workout.objects.create(owner=self.user, name="Push")
        self.series(self.session("2026-11-18T08:00:00-03:00", workout=same_name), ("25", 8, True))
        self.assertEqual(self.weeks()[0]["sessions"], [])
        choices_url = reverse("workouts:progress-workouts")
        self.assertEqual([row["id"] for row in self.client.get(choices_url).json()["workouts"]], [same_name.pk])
        self.assertEqual(self.client.get(reverse("workouts:workout-progress", args=[self.foreign.pk])).status_code, 404)
        for url in (choices_url, self.url):
            self.assertEqual(APIClient().get(url).status_code, 403)
