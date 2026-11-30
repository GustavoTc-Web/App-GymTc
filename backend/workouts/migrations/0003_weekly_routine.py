import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("workouts", "0002_workoutsession_sessionexercise_sessionset_and_more"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="WeeklyRoutine",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=100, verbose_name="nome")),
                ("owner", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="weekly_routine", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "constraints": [models.CheckConstraint(condition=models.Q(name__regex=r"\S"), name="weekly_routine_name_not_blank")],
            },
        ),
        migrations.CreateModel(
            name="WeeklyRoutineDay",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("weekday", models.PositiveSmallIntegerField()),
                ("routine", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="days", to="workouts.weeklyroutine")),
                ("workout", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="routine_days", to="workouts.workout")),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(fields=("routine", "weekday"), name="weekly_routine_unique_day"),
                    models.CheckConstraint(condition=models.Q(weekday__range=(1, 7)), name="weekly_routine_valid_day"),
                ],
            },
        ),
    ]
