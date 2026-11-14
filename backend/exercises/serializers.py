from rest_framework import serializers

from .models import Exercise


class ExerciseSerializer(serializers.ModelSerializer):
    has_demonstration = serializers.BooleanField(read_only=True)
    muscle_group_label = serializers.CharField(
        source="get_muscle_group_display",
        read_only=True,
    )
    equipment_label = serializers.CharField(
        source="get_equipment_display",
        read_only=True,
    )

    class Meta: 
        model = Exercise
        fields = (
            "id",
            "name",
            "muscle_group",
            "muscle_group_label",
            "equipment",
            "equipment_label",
            "has_demonstration",
        )
        read_only_fields = fields
