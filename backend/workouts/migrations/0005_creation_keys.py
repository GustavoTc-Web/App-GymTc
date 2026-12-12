from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("workouts", "0004_cardio_session")]
    operations = [
        migrations.AddField("workout", "creation_key", models.UUIDField(editable=False, null=True)),
        migrations.AddField("workout", "creation_hash", models.CharField(blank=True, editable=False, max_length=64)),
        migrations.AddConstraint("workout", models.UniqueConstraint(fields=("owner", "creation_key"), name="workout_unique_creation")),
        migrations.AddField("cardiosession", "creation_key", models.UUIDField(editable=False, null=True)),
        migrations.AddField("cardiosession", "creation_hash", models.CharField(blank=True, editable=False, max_length=64)),
        migrations.AddConstraint("cardiosession", models.UniqueConstraint(fields=("owner", "creation_key"), name="cardio_unique_creation")),
    ]
