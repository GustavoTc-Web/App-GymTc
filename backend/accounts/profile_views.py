from pathlib import Path

from django.db import transaction
from django.http import FileResponse, Http404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import User
from .photos import delete_old_photo, prepare_photo
from .serializers import UserSerializer


class PhotoCropSerializer(serializers.Serializer):
    crop_x = serializers.IntegerField(min_value=0, max_value=4096)
    crop_y = serializers.IntegerField(min_value=0, max_value=4096)
    crop_size = serializers.IntegerField(min_value=1, max_value=4096)


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class PhotoView(APIView):
    parser_classes = [MultiPartParser, JSONParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "profile_photo"

    @transaction.atomic
    def post(self, request):
        crop_fields = {"crop_x", "crop_y", "crop_size"}
        fields = set(request.data)
        if (fields not in ({"photo"}, {"photo"} | crop_fields)
                or len(request.FILES.getlist("photo")) != 1
                or any(len(request.data.getlist(field)) != 1 for field in fields)):
            raise ValidationError({"photo": "Envie uma foto e, para enquadrar, os três campos de recorte, sem outros campos."})
        crop = None
        if crop_fields <= fields:
            serializer = PhotoCropSerializer(data={key: request.data[key] for key in crop_fields})
            serializer.is_valid(raise_exception=True)
            crop = serializer.validated_data
        photo = prepare_photo(request.FILES["photo"], crop)
        user = User.objects.select_for_update().get(pk=request.user.pk)
        old_name = user.photo.name
        user.photo.save(photo.name, photo, save=False)
        try:
            user.save(update_fields=["photo"])
        except Exception:
            delete_old_photo(user.photo.name)
            raise
        transaction.on_commit(lambda: delete_old_photo(old_name))
        return Response({"user": UserSerializer(user).data})

    @transaction.atomic
    def delete(self, request):
        if request.data:
            raise ValidationError({"detail": "Não envie outros campos para remover sua foto."})
        user = User.objects.select_for_update().get(pk=request.user.pk)
        old_name = user.photo.name
        user.photo = ""
        user.save(update_fields=["photo"])
        transaction.on_commit(lambda: delete_old_photo(old_name))
        return Response({"user": UserSerializer(user).data})


@method_decorator(never_cache, name="dispatch")
class PhotoFileView(APIView):
    def get(self, request, version):
        photo = request.user.photo
        if not photo or Path(photo.name).stem != version:
            raise Http404()
        try:
            response = FileResponse(photo.open("rb"), content_type="image/jpeg")
        except OSError:
            raise Http404() from None
        response["X-Content-Type-Options"] = "nosniff"
        response["Content-Security-Policy"] = "default-src 'none'; sandbox"
        return response
