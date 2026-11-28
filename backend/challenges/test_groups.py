import hashlib
import secrets
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError, close_old_connections, transaction
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from workouts.models import WorkoutSession
from .models import GroupActivity, GroupInvite, GroupMembership, PrivateGroup


@override_settings(APP_PUBLIC_ORIGIN="http://localhost:5173")
class GroupTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = get_user_model().objects.create_user(email="owner@example.com", password="Teste_1964!", first_name="Ágata")
        cls.member = get_user_model().objects.create_user(email="member@example.com", password="Teste_1965!", first_name="João")
        cls.outsider = get_user_model().objects.create_user(email="outside@example.com", password="Teste_1966!")
        cls.group = PrivateGroup.objects.create(owner=cls.owner, name="Amigos", description="Privado")
        GroupMembership.objects.bulk_create([GroupMembership(group=cls.group, user=cls.owner), GroupMembership(group=cls.group, user=cls.member)])

    def setUp(self):
        cache.clear()
        self.client = self.client_for(self.owner)

    def client_for(self, user):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(user)
        return client

    def url(self, name, *args):
        return reverse(f"challenges:{name}", args=args)

    def write(self, name, data=None, *args, client=None, method="post"):
        client = client or self.client
        token = client.get(reverse("accounts:csrf")).json()["csrfToken"]
        return getattr(client, method)(self.url(name, *args), data or {}, format="json", HTTP_X_CSRFTOKEN=token)

    def invite(self):
        result = self.write("invites", {}, self.group.pk)
        self.assertEqual(result.status_code, 201, result.data)
        return result.json(), result.json()["url"].rsplit("/", 1)[-1]

    def session(self, user=None, status="completed"):
        # Um segundo evita fim anterior ao auto_now_add durante o INSERT do fixture.
        return WorkoutSession.objects.create(owner=user or self.member, start_key=uuid.uuid4(), workout_name="NOME SECRETO", status=status,
                                             ended_at=None if status == "in_progress" else timezone.now() + timedelta(seconds=1))

    def share(self, session, client=None):
        return self.write("activities", {"session_id": session.pk}, self.group.pk, client=client or self.client_for(self.member))

    def test_create_lists_only_own_and_trims(self):
        result = self.write("groups", {"name": "  Café dos amigos  ", "description": " oi "})
        self.assertEqual(result.status_code, 201)
        group = PrivateGroup.objects.get(pk=result.data["id"])
        self.assertEqual((group.owner, group.name, group.description), (self.owner, "Café dos amigos", "oi"))
        self.assertTrue(group.memberships.filter(user=self.owner).exists())
        self.assertEqual(self.client_for(self.outsider).get(self.url("groups")).json(), [])
        self.assertEqual(len(self.client.get(self.url("groups")).json()), 2)

    def test_rejects_blank_long_name_description_and_owner_payload(self):
        for payload in [{"name": "  "}, {"name": "x" * 101}, {"name": "Grupo", "description": "x" * 2001}, {"name": "Grupo", "owner": self.outsider.pk}, {"name": "Grupo", "is_staff": True}]:
            self.assertEqual(self.write("groups", payload).status_code, 400)
        self.assertEqual(PrivateGroup.objects.count(), 1)

    def test_members_see_minimum_details_no_email_or_private_history(self):
        result = self.client_for(self.member).get(self.url("group-detail", self.group.pk))
        self.assertEqual(result.status_code, 200)
        self.assertEqual(set(result.json()), {"id", "name", "description", "is_responsible", "photo_url", "members"})
        self.assertEqual(set(result.json()["members"][0]), {"id", "display_name", "is_responsible", "photo_url"})
        self.assertNotIn("email", str(result.json()))
        session = self.session(self.owner)
        self.assertEqual(self.client_for(self.member).get(reverse("workouts:session-detail", args=[session.pk])).status_code, 404)

    def test_outsider_gets_404_for_every_group_operation(self):
        outsider = self.client_for(self.outsider)
        invite, _ = self.invite()
        session = self.session()
        activity = self.share(session).data
        for name, args in [("group-detail", [self.group.pk]), ("invites", [self.group.pk]), ("activities", [self.group.pk])]:
            self.assertEqual(outsider.get(self.url(name, *args)).status_code, 404)
        operations = [("group-leave", {}, [self.group.pk]), ("group-close", {}, [self.group.pk]), ("invites", {}, [self.group.pk]), ("invite-revoke", {}, [self.group.pk, invite["id"]]), ("member-remove", {}, [self.group.pk, self.member.pk]), ("activities", {"session_id": session.pk}, [self.group.pk]), ("activity-remove", {}, [self.group.pk, activity["id"]])]
        for name, data, args in operations:
            self.assertEqual(self.write(name, data, *args, client=outsider).status_code, 404, name)
        self.assertEqual(self.write("group-detail", {"name": "Ataque"}, self.group.pk, client=outsider, method="patch").status_code, 404)

    def test_anonymous_denied(self):
        client = APIClient(enforce_csrf_checks=True)
        self.assertEqual(client.get(self.url("groups")).status_code, 403)
        self.assertEqual(client.get(self.url("group-detail", self.group.pk)).status_code, 403)
        for name in ["invite-preview", "invite-accept", "groups"]:
            self.assertEqual(self.write(name, {"token": secrets.token_urlsafe(32)}, client=client).status_code, 403)

    def test_staff_without_membership_has_no_special_group_access(self):
        self.outsider.is_staff = True
        self.outsider.is_superuser = True
        self.outsider.save()
        client = self.client_for(self.outsider)
        self.assertEqual(client.get(self.url("group-detail", self.group.pk)).status_code, 404)
        self.assertEqual(self.write("group-close", {}, self.group.pk, client=client).status_code, 404)

    def test_all_writes_require_real_csrf(self):
        invite, raw = self.invite()
        activity = self.share(self.session(self.owner), client=self.client).data
        operations = [("groups", []), ("group-detail", [self.group.pk]), ("group-leave", [self.group.pk]), ("group-close", [self.group.pk]), ("member-remove", [self.group.pk, self.member.pk]), ("invites", [self.group.pk]), ("invite-revoke", [self.group.pk, invite["id"]]), ("activities", [self.group.pk]), ("activity-remove", [self.group.pk, activity["id"]]), ("invite-preview", []), ("invite-accept", [])]
        for name, args in operations:
            client = self.client_for(self.owner)
            method = client.patch if name == "group-detail" else client.post
            result = method(self.url(name, *args), {"token": raw}, format="json")
            self.assertEqual(result.status_code, 403, name)
            self.assertEqual(result.json()["code"], "csrf_failed")
        self.assertEqual(GroupMembership.objects.count(), 2)
        self.assertIsNone(PrivateGroup.objects.get(pk=self.group.pk).closed_at)

    def test_edit_owner_only_and_cannot_transfer_ownership(self):
        result = self.write("group-detail", {"name": " Novo ", "description": "Outro"}, self.group.pk, method="patch")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.data["name"], "Novo")
        self.assertEqual(self.write("group-detail", {"owner": self.member.pk}, self.group.pk, method="patch").status_code, 400)
        self.assertEqual(self.write("group-detail", {"name": "Alterado"}, self.group.pk, client=self.client_for(self.member), method="patch").status_code, 403)
        self.group.refresh_from_db()
        self.assertEqual(self.group.owner, self.owner)

    def test_member_cannot_administer_or_remove_owner(self):
        invite, _ = self.invite()
        member = self.client_for(self.member)
        for name, args in [("invites", [self.group.pk]), ("group-close", [self.group.pk]), ("member-remove", [self.group.pk, self.owner.pk]), ("invite-revoke", [self.group.pk, invite["id"]])]:
            self.assertEqual(self.write(name, {}, *args, client=member).status_code, 403)
        self.assertEqual(member.get(self.url("invites", self.group.pk)).status_code, 403)
        self.assertEqual(self.write("member-remove", {}, self.group.pk, self.owner.pk).status_code, 400)

    def test_invite_hash_origin_expiry_and_no_token_in_listing(self):
        data, raw = self.invite()
        self.assertTrue(data["url"].startswith("http://localhost:5173/#/convite/"))
        invite = GroupInvite.objects.get(pk=data["id"])
        self.assertEqual(invite.token_hash, hashlib.sha256(raw.encode()).hexdigest())
        self.assertNotIn(raw, str(invite.__dict__))
        self.assertAlmostEqual((invite.expires_at - invite.created_at).total_seconds(), 7 * 86400, delta=2)
        response = self.client.get(self.url("invites", self.group.pk))
        self.assertNotIn(raw, str(response.data))
        self.assertNotIn("token_hash", str(response.data))
        self.assertIn("no-store", response["Cache-Control"])

    @override_settings(APP_PUBLIC_ORIGIN="https://gymtc.example.test")
    def test_invite_uses_configured_origin_not_request_host(self):
        data, _ = self.invite()
        self.assertTrue(data["url"].startswith("https://gymtc.example.test/#/convite/"))

    @override_settings(APP_PUBLIC_ORIGIN="")
    def test_missing_origin_does_not_invent_link(self):
        self.assertEqual(self.write("invites", {}, self.group.pk).status_code, 400)
        self.assertFalse(GroupInvite.objects.exists())

    def test_preview_and_get_do_not_join_then_accept_idempotent(self):
        _, raw = self.invite()
        client = self.client_for(self.outsider)
        self.assertEqual(client.get(self.url("invite-accept")).status_code, 405)
        result = self.write("invite-preview", {"token": raw}, client=client)
        self.assertEqual(set(result.data), {"name", "expires_at", "is_member"})
        self.assertFalse(result.data["is_member"])
        self.assertEqual(GroupMembership.objects.count(), 2)
        for expected in [201, 200]:
            self.assertEqual(self.write("invite-accept", {"token": raw}, client=client).status_code, expected)
        self.assertEqual(GroupMembership.objects.count(), 3)
        self.assertEqual(client.get(self.url("group-detail", self.group.pk)).status_code, 200)

    def test_invalid_expired_and_revoked_invites(self):
        data, raw = self.invite()
        client = self.client_for(self.outsider)
        for name in ["invite-preview", "invite-accept"]:
            self.assertEqual(self.write(name, {"token": secrets.token_urlsafe(32)}, client=client).status_code, 404)
            self.assertEqual(self.write(name, {"token": "invalid"}, client=client).status_code, 400)
        GroupInvite.objects.filter(pk=data["id"]).update(created_at=timezone.now()-timedelta(days=8), expires_at=timezone.now()-timedelta(days=1))
        for name in ["invite-preview", "invite-accept"]:
            response = self.write(name, {"token": raw}, client=client)
            self.assertEqual(response.status_code, 404)
            self.assertIn("expirou", response.data["detail"])
        data, raw = self.invite()
        self.assertEqual(self.write("invite-revoke", {}, self.group.pk, data["id"]).data["status"], "revoked")
        for name in ["invite-preview", "invite-accept"]:
            response = self.write(name, {"token": raw}, client=client)
            self.assertEqual(response.status_code, 404)
            self.assertIn("revogado", response.data["detail"])
        self.assertEqual(GroupMembership.objects.count(), 2)

    def test_cannot_revoke_invite_or_remove_member_from_another_group(self):
        other = PrivateGroup.objects.create(owner=self.owner, name="Outro")
        GroupMembership.objects.create(group=other, user=self.owner)
        data, _ = self.invite()
        self.assertEqual(self.write("invite-revoke", {}, other.pk, data["id"]).status_code, 404)
        self.assertEqual(self.write("member-remove", {}, other.pk, self.member.pk).status_code, 404)

    def test_owner_cannot_leave_with_members_and_alone_closes(self):
        self.assertEqual(self.write("group-leave", {}, self.group.pk).status_code, 400)
        self.assertEqual(self.write("group-leave", {}, self.group.pk, client=self.client_for(self.member)).status_code, 200)
        self.assertEqual(self.write("group-leave", {}, self.group.pk).status_code, 200)
        self.group.refresh_from_db()
        self.assertIsNotNone(self.group.closed_at)
        self.assertEqual(self.client.get(self.url("groups")).json(), [])

    def test_leave_and_remove_delete_only_shares_keep_sessions(self):
        session = self.session()
        self.share(session)
        member = self.client_for(self.member)
        self.assertEqual(self.write("group-leave", {}, self.group.pk, client=member).status_code, 200)
        self.assertEqual(member.get(self.url("group-detail", self.group.pk)).status_code, 404)
        self.assertFalse(GroupActivity.objects.exists())
        self.assertTrue(WorkoutSession.objects.filter(pk=session.pk).exists())
        GroupMembership.objects.create(group=self.group, user=self.member)
        self.share(session)
        self.assertEqual(self.write("member-remove", {}, self.group.pk, self.member.pk).status_code, 200)
        self.assertEqual(member.get(self.url("activities", self.group.pk)).status_code, 404)
        self.assertFalse(GroupActivity.objects.exists())
        self.assertTrue(WorkoutSession.objects.filter(pk=session.pk).exists())

    def test_close_revokes_invites_blocks_members_preserves_personal_data(self):
        data, raw = self.invite()
        session = self.session()
        self.share(session)
        self.assertEqual(self.write("group-close", {}, self.group.pk).status_code, 200)
        self.assertIsNotNone(GroupInvite.objects.get(pk=data["id"]).revoked_at)
        self.assertFalse(GroupActivity.objects.exists())
        for user in [self.owner, self.member, self.outsider]:
            client = self.client_for(user)
            self.assertEqual(client.get(self.url("group-detail", self.group.pk)).status_code, 404)
            self.assertEqual(self.write("invite-accept", {"token": raw}, client=client).status_code, 404)
        self.assertTrue(WorkoutSession.objects.filter(pk=session.pk).exists())

    def test_explicit_share_only_minimum_payload_and_idempotence(self):
        session = self.session()
        self.assertFalse(GroupActivity.objects.exists())
        result = self.share(session)
        self.assertEqual(result.status_code, 201)
        self.assertEqual(set(result.data), {"id", "display_name", "completed_at", "published_at", "is_own", "caption",
                                            "photo_url", "author_photo_url", "workout_linked"})
        self.assertEqual(result.data["display_name"], "João")
        self.assertEqual(self.share(session).status_code, 200)
        self.assertEqual(GroupActivity.objects.count(), 1)
        result = self.client.get(self.url("activities", self.group.pk))
        self.assertFalse(result.data["results"][0]["is_own"])
        self.assertNotIn("NOME SECRETO", str(result.data))
        self.assertNotIn("session_id", str(result.data))

    def test_finishing_through_api_does_not_share_and_sharing_never_changes_history(self):
        from exercises.models import Exercise
        from workouts.models import Workout, WorkoutExercise

        exercise = Exercise.objects.create(name="Exercício de teste", muscle_group="chest", equipment="dumbbell")
        workout = Workout.objects.create(owner=self.owner, name="Ficha privada")
        WorkoutExercise.objects.create(workout=workout, exercise=exercise, position=1, sets=1, repetitions_min=8, repetitions_max=12)
        token = self.client.get(reverse("accounts:csrf")).json()["csrfToken"]
        headers = {"format": "json", "HTTP_X_CSRFTOKEN": token}
        result = self.client.post(reverse("workouts:sessions"), {"workout_id": workout.pk, "start_key": str(uuid.uuid4())}, **headers)
        self.assertEqual(result.status_code, 201)
        session = result.json()
        url = reverse("workouts:session-detail", args=[session["id"]])
        result = self.client.put(url, {"revision": session["revision"], "sets": [{"id": session["exercises"][0]["sets"][0]["id"], "load_kg": "8.500", "repetitions": 10, "completed": True}]}, **headers)
        self.assertEqual(result.status_code, 200)
        result = self.client.post(url, {"revision": result.data["revision"], "action": "completed"}, **headers)
        self.assertEqual(result.status_code, 200)
        before = self.client.get(url).json()
        self.assertFalse(GroupActivity.objects.exists())
        result = self.write("activities", {"session_id": session["id"]}, self.group.pk)
        self.assertEqual(result.status_code, 201)
        self.write("activity-remove", {}, self.group.pk, result.data["id"])
        self.assertEqual(self.client.get(url).json(), before)

    def test_cannot_share_foreign_in_progress_cancelled_or_modify_payload(self):
        member = self.client_for(self.member)
        for session in [self.session(self.owner), self.session(status="in_progress"), self.session(status="cancelled")]:
            self.assertEqual(self.share(session, member).status_code, 404)
        session = self.session()
        self.assertEqual(self.write("activities", {"session_id": session.pk, "display_name": "Fraude"}, self.group.pk, client=member).status_code, 400)
        self.assertFalse(GroupActivity.objects.exists())

    def test_remove_own_share_only_including_owner(self):
        session = self.session()
        activity = self.share(session).data
        self.assertEqual(self.write("activity-remove", {}, self.group.pk, activity["id"]).status_code, 404)
        self.assertEqual(self.write("activity-remove", {}, self.group.pk, activity["id"], client=self.client_for(self.member)).status_code, 200)
        self.assertFalse(GroupActivity.objects.exists())
        self.assertTrue(WorkoutSession.objects.filter(pk=session.pk).exists())

    def test_old_account_without_name_uses_safe_display_fallback(self):
        GroupMembership.objects.create(group=self.group, user=self.outsider)
        result = self.share(self.session(self.outsider), client=self.client_for(self.outsider))
        self.assertEqual(result.data["display_name"], "Participante")
        self.assertNotIn(self.outsider.email, str(result.data))

    def test_revoke_does_not_remove_existing_members_and_rejoin_does_not_restore_shares(self):
        data, raw = self.invite()
        member = self.client_for(self.member)
        self.share(self.session())
        self.write("member-remove", {}, self.group.pk, self.member.pk)
        self.assertEqual(self.write("invite-accept", {"token": raw}, client=member).status_code, 201)
        self.assertFalse(GroupActivity.objects.exists())
        self.write("invite-revoke", {}, self.group.pk, data["id"])
        self.assertEqual(member.get(self.url("group-detail", self.group.pk)).status_code, 200)

    def test_cannot_remove_activity_id_through_another_group(self):
        activity = self.share(self.session()).data
        other = PrivateGroup.objects.create(owner=self.member, name="Outro")
        GroupMembership.objects.create(group=other, user=self.member)
        self.assertEqual(self.write("activity-remove", {}, other.pk, activity["id"], client=self.client_for(self.member)).status_code, 404)
        self.assertTrue(GroupActivity.objects.filter(pk=activity["id"]).exists())

    def test_activity_pagination_query_count_and_private_fields(self):
        for _ in range(21):
            session = self.session()
            GroupActivity.objects.create(group=self.group, user=self.member, session=session, display_name="João", completed_at=session.ended_at)
        # 2 auth + grupo + membership + count + página. Sem consulta por atividade.
        with self.assertNumQueries(6):
            result = self.client.get(self.url("activities", self.group.pk))
        self.assertEqual(result.data["count"], 21)
        self.assertEqual(len(result.data["results"]), 20)
        second = self.client.get(self.url("activities", self.group.pk) + "?page=2")
        self.assertEqual(len(second.data["results"]), 1)
        self.assertNotIn(second.data["results"][0]["id"], [item["id"] for item in result.data["results"]])

    def test_database_constraints(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            GroupMembership.objects.create(group=self.group, user=self.owner)
        with self.assertRaises(IntegrityError), transaction.atomic():
            PrivateGroup.objects.create(owner=self.owner, name="  ")
        session = self.session()
        self.share(session)
        with self.assertRaises(IntegrityError), transaction.atomic():
            GroupActivity.objects.create(group=self.group, user=self.member, session=session, completed_at=session.ended_at)

    def test_create_rollback_on_membership_failure(self):
        with patch("challenges.views.GroupMembership.objects.create", side_effect=RuntimeError("test")):
            self.assertEqual(self.write("groups", {"name": "Não persistir"}).status_code, 500)
        self.assertEqual(PrivateGroup.objects.count(), 1)


@override_settings(APP_PUBLIC_ORIGIN="http://localhost:5173")
class ConcurrentJoinTests(TransactionTestCase):
    def test_simultaneous_accept_creates_one_membership(self):
        owner = get_user_model().objects.create_user(email="c-owner@example.com")
        member = get_user_model().objects.create_user(email="c-member@example.com")
        group = PrivateGroup.objects.create(owner=owner, name="Concorrência")
        GroupMembership.objects.create(group=group, user=owner)
        raw = secrets.token_urlsafe(32)
        GroupInvite.objects.create(group=group, created_by=owner, token_hash=hashlib.sha256(raw.encode()).hexdigest(), expires_at=timezone.now()+timedelta(days=7))
        barrier = Barrier(2)

        def join():
            close_old_connections()
            try:
                client = APIClient(enforce_csrf_checks=True)
                client.force_login(get_user_model().objects.get(pk=member.pk))
                token = client.get(reverse("accounts:csrf")).json()["csrfToken"]
                barrier.wait(timeout=10)
                return client.post(reverse("challenges:invite-accept"), {"token": raw}, format="json", HTTP_X_CSRFTOKEN=token).status_code
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(join) for _ in range(2)]
            self.assertEqual(sorted(future.result(timeout=20) for future in futures), [200, 201])
        self.assertEqual(GroupMembership.objects.filter(group=group, user=member).count(), 1)
