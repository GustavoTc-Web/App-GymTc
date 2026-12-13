import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("workouts", "0005_creation_keys"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField("weeklyroutine", "is_active", models.BooleanField(default=True)),
        migrations.AlterField("weeklyroutine", "owner", models.ForeignKey(
            on_delete=django.db.models.deletion.CASCADE, related_name="weekly_routines",
            to=settings.AUTH_USER_MODEL,
        )),
        migrations.AddConstraint("weeklyroutine", models.UniqueConstraint(
            fields=["owner"], condition=models.Q(is_active=True), name="weekly_routine_one_active",
        )),
    ]
