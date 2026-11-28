from django.core.management.base import BaseCommand
from django.db import transaction

from exercises.models import Exercise


class Command(BaseCommand):
    help = "Preenche um catálogo novo do beta sem alterar um catálogo existente."

    @transaction.atomic
    def handle(self, *args, **options):
        if Exercise.objects.exists():
            self.stdout.write("Catálogo existente preservado.")
            return
        rows = [
            ("Agachamento livre", "quadriceps", "barbell"),
            ("Cadeira extensora", "quadriceps", "machine"),
            ("Mesa flexora", "hamstrings", "machine"),
            ("Levantamento terra romeno", "hamstrings", "barbell"),
            ("Elevação pélvica", "glutes", "barbell"),
            ("Panturrilha em pé", "calves", "machine"),
            ("Cadeira adutora", "adductors", "machine"),
            ("Supino reto com barra", "chest", "barbell"),
            ("Supino reto com halteres", "chest", "dumbbell"),
            ("Peck Deck", "chest", "machine"),
            ("Puxada frontal", "back", "cable"),
            ("Remada baixa", "back", "cable"),
            ("Remada unilateral", "back", "dumbbell"),
            ("Desenvolvimento com halteres", "shoulders", "dumbbell"),
            ("Elevação lateral", "shoulders", "dumbbell"),
            ("Rosca direta", "biceps", "barbell"),
            ("Rosca alternada", "biceps", "dumbbell"),
            ("Tríceps na polia", "triceps", "cable"),
            ("Flexão de punho", "forearms", "dumbbell"),
            ("Abdominal no solo", "abdominals", "bodyweight"),
        ]
        Exercise.objects.bulk_create(Exercise(name=name, muscle_group=group, equipment=equipment) for name, group, equipment in rows)
        self.stdout.write(self.style.SUCCESS(f"{len(rows)} exercícios adicionados ao catálogo inicial."))
