from rest_framework import serializers


class StrictSerializer(serializers.Serializer):
    def to_internal_value(self, data):
        if isinstance(data, dict) and set(data) - set(self.fields):
            raise serializers.ValidationError({"non_field_errors": ["Envie somente os campos indicados para esta operação."]})
        if hasattr(data, "getlist") and any(len(data.getlist(field)) != 1 for field in data):
            raise serializers.ValidationError({"non_field_errors": ["Envie cada campo uma única vez."]})
        return super().to_internal_value(data)


class GroupInput(StrictSerializer):
    name = serializers.CharField(max_length=100, trim_whitespace=True)
    description = serializers.CharField(max_length=2000, allow_blank=True, required=False, default="")


class InviteInput(StrictSerializer):
    token = serializers.RegexField(r"^[A-Za-z0-9_-]{43}$", write_only=True)


class ShareInput(StrictSerializer):
    session_id = serializers.IntegerField(min_value=1, required=False)
    caption = serializers.CharField(max_length=500, allow_blank=True, required=False, default="")
    photo = serializers.FileField(required=False)

    def validate(self, attrs):
        if "session_id" not in attrs and "photo" not in attrs:
            raise serializers.ValidationError("Escolha uma foto ou vincule um treino concluído.")
        return attrs


class GroupPhotoInput(StrictSerializer):
    photo = serializers.FileField()


def validated(serializer_class, data, **kwargs):
    serializer = serializer_class(data=data, **kwargs)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data
