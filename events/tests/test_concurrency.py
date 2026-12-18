"""Test de concurrence RG11 : verrou sur la ligne de l'événement.

Échoue tant que events/services/registrations.py n'est pas implémenté.
À lancer de préférence sur PostgreSQL (docker compose up -d db).
"""
import threading
from datetime import timedelta

import pytest
from django.db import connection
from django.test import TransactionTestCase
from django.utils import timezone

from accounts.models import Role, User
from events.exceptions import EventFull
from events.models import Event, EventStatus, Registration, RegistrationStatus
from events.services.registrations import register_for_event


class TestConcurrentRegistration(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        self.organizer = User.objects.create_user(
            "organizer-concurrency@example.com",
            "Str0ng-Pass-123!",
            role=Role.EVENTMANAGER,
        )
        start = timezone.now() + timedelta(days=3)
        self.event = Event.objects.create(
            title="Dernière place",
            organizer=self.organizer,
            status=EventStatus.PUBLISHED,
            capacity=1,
            start_at=start,
            end_at=start + timedelta(hours=2),
        )
        self.users = [
            User.objects.create_user(
                f"thread-{index}@example.com",
                "Str0ng-Pass-123!",
                role=Role.UTILISATEUR,
            )
            for index in range(4)
        ]

    @pytest.mark.core
    def test_only_one_thread_registers_when_capacity_is_one(self):
        barrier = threading.Barrier(len(self.users))
        outcomes = []
        outcomes_lock = threading.Lock()

        def worker(user):
            outcome = None
            try:
                barrier.wait(timeout=10)
                register_for_event(user, self.event)
                outcome = "ok"
            except EventFull:
                outcome = "full"
            except Exception as exc:  # noqa: BLE001 - remonté dans l'assertion
                outcome = f"error:{exc!r}"
            finally:
                connection.close()
                with outcomes_lock:
                    outcomes.append(outcome)

        threads = [
            threading.Thread(target=worker, args=(user,)) for user in self.users
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

        self.assertEqual(len(outcomes), len(self.users))
        self.assertEqual(
            outcomes.count("ok"),
            1,
            f"Un seul thread doit réussir : {outcomes}",
        )
        self.assertEqual(outcomes.count("full"), len(self.users) - 1)
        confirmed = Registration.objects.filter(
            event=self.event, status=RegistrationStatus.CONFIRMED
        )
        self.assertEqual(confirmed.count(), 1)
        self.assertEqual(
            Registration.objects.filter(event=self.event).count(), 1
        )
