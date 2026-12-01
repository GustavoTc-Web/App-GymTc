from decimal import Decimal

import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("workouts", "0003_weekly_routine"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="CardioSession",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("modality", models.CharField(choices=[
                    ("walking", "Caminhada"), ("running", "Corrida"), ("cycling", "Bicicleta"),
                    ("stairs", "Escada"), ("elliptical", "Elíptico"), ("other", "Outra"),
                ], max_length=12)),
                ("performed_on", models.DateField()),
                ("duration_minutes", models.PositiveIntegerField(validators=[django.core.validators.MinValueValidator(1)])),
                ("distance_km", models.DecimalField(blank=True, decimal_places=3, max_digits=8, null=True, validators=[django.core.validators.MinValueValidator(Decimal("0.001"))])),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="cardio_sessions", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ["-performed_on", "-id"],
                "indexes": [models.Index(fields=["owner", "-performed_on", "-id"], name="cardio_owner_date_id")],
                "constraints": [
                    models.CheckConstraint(condition=models.Q(duration_minutes__gt=0), name="cardio_positive_duration"),
                    models.CheckConstraint(condition=models.Q(distance_km__isnull=True) | models.Q(distance_km__gt=0), name="cardio_positive_distance"),
                ],
            },
        ),
    ]
