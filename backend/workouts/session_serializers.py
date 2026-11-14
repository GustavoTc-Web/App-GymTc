from rest_framework import serializers

from .models import SessionExercise, SessionSet, WorkoutSession


class StrictInputSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        if isinstance(data, dict) and set(data) - set(self.fields):
            raise serializers.ValidationError({"non_field_errors": ["Envie somente os campos documentados para esta operação."]})
        return super().to_internal_value(data)


class StartSessionSerializer(StrictInputSerializer):
    workout_id = serializers.IntegerField(min_value=1)
    start_key = serializers.UUIDField()


class SessionSetInputSerializer(StrictInputSerializer):
    id = serializers.IntegerField(min_value=1)
    load_kg = serializers.DecimalField(max_digits=8, decimal_places=3, min_value=0, allow_null=True)
    repetitions = serializers.IntegerField(min_value=1, max_value=2147483647, allow_null=True)
    completed = serializers.BooleanField()

    def validate(self, attrs):
        if attrs["completed"] and (attrs["load_kg"] is None or attrs["repetitions"] is None):
            raise serializers.ValidationError("Para concluir a série, informe carga (inclusive zero) e repetições.")
        return attrs


class ProgressSerializer(StrictInputSerializer):
    revision = serializers.IntegerField(min_value=0, max_value=2147483647)
    sets = SessionSetInputSerializer(many=True, allow_empty=False, max_length=2000)

    def validate_sets(self, value):
        ids = [item["id"] for item in value]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError("Cada série deve ser enviada uma única vez.")
        return value


class EndSessionSerializer(StrictInputSerializer):
    action = serializers.ChoiceField(choices=["completed", "cancelled"])
    revision = serializers.IntegerField(min_value=0, max_value=2147483647)


class SessionSetSerializer(serializers.ModelSerializer):
    class Meta:
        model = SessionSet
        fields = ("id", "position", "load_kg", "repetitions", "completed")
        read_only_fields = fields


class SessionExerciseSerializer(serializers.ModelSerializer):
    sets = SessionSetSerializer(many=True, read_only=True)
    demonstration_exercise = serializers.SerializerMethodField()

    def get_demonstration_exercise(self, obj):
        source = obj.source_exercise
        if source is None:
            return None
        return {"id": source.pk, "name": source.name, "has_demonstration": source.has_demonstration}

    class Meta:
        model = SessionExercise
        fields = ("id", "source_exercise", "exercise_name", "muscle_group", "muscle_group_label", "equipment", "equipment_label", "position", "planned_sets", "repetitions_min", "repetitions_max", "sets", "demonstration_exercise")
        read_only_fields = fields


class SessionSummarySerializer(serializers.ModelSerializer):
    duration_seconds = serializers.SerializerMethodField()

    def get_duration_seconds(self, obj):
        if obj.ended_at is None:
            return None
        return int((obj.ended_at - obj.started_at).total_seconds())

    class Meta:
        model = WorkoutSession
        fields = ("id", "source_workout", "workout_name", "status", "started_at", "ended_at", "duration_seconds", "revision")
        read_only_fields = fields


class SessionSerializer(SessionSummarySerializer):
    exercises = SessionExerciseSerializer(many=True, read_only=True)

    class Meta(SessionSummarySerializer.Meta):
        fields = SessionSummarySerializer.Meta.fields + ("exercises",)
        read_only_fields = fields
