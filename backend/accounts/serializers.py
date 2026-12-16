from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from pathlib import Path
from django.urls import reverse

from .models import User


class UserSerializer(serializers.ModelSerializer):
    photo_url = serializers.SerializerMethodField()

    def get_photo_url(self, user):
        return reverse("accounts:photo", kwargs={"version": Path(user.photo.name).stem}) if user.photo else None

    class Meta:
        model = User
        fields = ("id", "email", "first_name", "photo_url")
        read_only_fields = fields


class RegisterSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=User._meta.get_field("first_name").max_length)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=4096)
    password_confirmation = serializers.CharField(write_only=True, trim_whitespace=False, max_length=4096)

    def validate_email(self, value):
        email = User.objects.normalize_email(value)
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError("Já existe uma conta com este e-mail.")
        return email

    def validate(self, attrs):
        if set(self.initial_data) - set(self.fields):
            raise serializers.ValidationError("Envie apenas nome, e-mail, senha e confirmação de senha.")
        if attrs["password"] != attrs["password_confirmation"]:
            raise serializers.ValidationError({"password_confirmation": "As senhas não coincidem."})
        try:
            validate_password(attrs["password"], user=User(email=attrs["email"], first_name=attrs["first_name"]))
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from None
        return attrs

    def create(self, validated_data):
        # Lista explícita: o cliente nunca escolhe flags, grupos ou permissões.
        return User.objects.create_user(
            first_name=validated_data["first_name"],
            email=validated_data["email"],
            password=validated_data["password"],
            is_staff=False,
            is_superuser=False,
        )


class UpdateNameSerializer(serializers.Serializer):
    # CharField remove espaços externos e recusa branco; sem regex que limite nomes.
    first_name = serializers.CharField(max_length=User._meta.get_field("first_name").max_length)

    def validate(self, attrs):
        if set(self.initial_data) - {"first_name"}:
            raise serializers.ValidationError("Envie apenas o nome. Outros dados não podem ser alterados aqui.")
        return attrs

    def update(self, instance, validated_data):
        instance.first_name = validated_data["first_name"]
        instance.save(update_fields=["first_name"])
        return instance


class LoginSerializer(serializers.Serializer):
    remember_me = serializers.BooleanField(default=False)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, trim_whitespace=False, max_length=4096)

    def validate_email(self, value):
        return User.objects.normalize_email(value)
