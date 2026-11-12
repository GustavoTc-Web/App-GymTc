from rest_framework import serializers

from exercises.models import Exercise
from exercises.serializers import ExerciseSerializer
from .models import Workout, WorkoutExercise


class LinkedExerciseSerializer(ExerciseSerializer):
    class Meta(ExerciseSerializer.Meta):
        fields = ExerciseSerializer.Meta.fields + ("is_active",)
        read_only_fields = fields


class WorkoutItemSerializer(serializers.ModelSerializer):
    exercise = LinkedExerciseSerializer(read_only=True)

    class Meta:
        model = WorkoutExercise
        fields = ("id", "exercise", "position", "sets", "repetitions_min", "repetitions_max")
        read_only_fields = fields


class WorkoutSerializer(serializers.ModelSerializer):
    items = WorkoutItemSerializer(many=True, read_only=True)

    class Meta:
        model = Workout
        fields = ("id", "name", "description", "is_active", "created_at", "updated_at", "items")
        read_only_fields = fields


class WorkoutItemInputSerializer(serializers.Serializer):
    id = serializers.IntegerField(min_value=1, required=False)
    exercise_id = serializers.IntegerField(min_value=1)
    position = serializers.IntegerField(min_value=1, max_value=2147483647)
    sets = serializers.IntegerField(min_value=1, max_value=2147483647)
    repetitions_min = serializers.IntegerField(min_value=1, max_value=2147483647)
    repetitions_max = serializers.IntegerField(min_value=1, max_value=2147483647)

    def to_internal_value(self, data):
        if isinstance(data, dict) and set(data) - set(self.fields):
            raise serializers.ValidationError("Envie somente ID do item, exercício, posição, séries e repetições.")
        return super().to_internal_value(data)

    def validate(self, attrs):
        if attrs["repetitions_max"] < attrs["repetitions_min"]:
            raise serializers.ValidationError({"repetitions_max": "O máximo deve ser maior ou igual ao mínimo."})
        return attrs


class WorkoutWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=Workout._meta.get_field("name").max_length)
    description = serializers.CharField(allow_blank=True, default="", max_length=5000)
    items = WorkoutItemInputSerializer(many=True, required=False)

    def validate(self, attrs):
        if set(self.initial_data) - set(self.fields):
            raise serializers.ValidationError("Envie somente nome, descrição e itens. O proprietário é definido pela sessão.")
        if self.instance is not None and "items" not in attrs:
            raise serializers.ValidationError({"items": "Envie a lista completa de itens, mesmo quando vazia."})
        items = attrs.setdefault("items", [])
        positions = [item["position"] for item in items]
        if len(set(positions)) != len(positions):
            raise serializers.ValidationError({"items": "Cada posição deve ser única na ficha."})

        # A view já bloqueou a ficha na transação; IDs são limitados a esse pai.
        existing = {item.pk: item for item in self.instance.items.all()} if self.instance else {}
        ids = [item["id"] for item in items if "id" in item]
        if len(set(ids)) != len(ids) or any(pk not in existing for pk in ids):
            raise serializers.ValidationError({"items": "Há IDs repetidos ou itens que não pertencem a esta ficha."})

        # Uma consulta para todos os exercícios; também protege desativação
        # concorrente pelo Admin até o término deste salvamento.
        exercises = {exercise.pk: exercise for exercise in Exercise.objects.select_for_update().filter(
            pk__in={item["exercise_id"] for item in items},
        ).order_by("pk")}
        for index, item in enumerate(items, start=1):
            exercise = exercises.get(item["exercise_id"])
            previous = existing.get(item.get("id"))
            if exercise is None:
                raise serializers.ValidationError({"items": f"Item {index}: exercício não encontrado."})
            if not exercise.is_active and (previous is None or previous.exercise_id != exercise.pk):
                raise serializers.ValidationError({"items": f"Item {index}: exercício indisponível para novas inclusões."})
        return attrs

    def create(self, validated_data):
        items = validated_data.pop("items")
        workout = Workout.objects.create(owner=self.context["request"].user, **validated_data)
        self.save_items(workout, items)
        return workout

    def update(self, instance, validated_data):
        items = validated_data.pop("items")
        instance.name = validated_data["name"]
        instance.description = validated_data["description"]
        instance.save()
        self.save_items(instance, items)
        return instance

    def save_items(self, workout, items):
        kept_ids = [item["id"] for item in items if "id" in item]
        workout.items.exclude(pk__in=kept_ids).delete()
        for data in items:
            values = dict(data)
            item_id = values.pop("id", None)
            if item_id is None:
                WorkoutExercise.objects.create(workout=workout, **values)
            else:
                # Nunca buscar o item por ID global: limitar ao pai validado.
                item = workout.items.get(pk=item_id)
                for field, value in values.items():
                    setattr(item, field, value)
                item.save()


class WorkoutStatusSerializer(serializers.Serializer):
    is_active = serializers.BooleanField()

    def validate(self, attrs):
        if set(self.initial_data) != {"is_active"}:
            raise serializers.ValidationError("Envie somente a situação ativa/inativa.")
        return attrs
