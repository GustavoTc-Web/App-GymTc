from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image, ImageOps
from rest_framework.test import APIClient

from .models import User


class PhotoCropTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(email="crop@example.test", password="Crop_test_9581!")
        cls.other = User.objects.create_user(email="crop-other@example.test", password="Crop_other_9582!")

    def setUp(self):
        cache.clear()
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.media = Path(temp.name)
        settings = override_settings(MEDIA_ROOT=temp.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.force_login(self.user)

    def image(self, size=(300, 200), orientation=None):
        # Faixas assimétricas permitem detectar recorte central ou orientação errada.
        image = Image.new("RGB", size, "red")
        image.paste("lime", (size[0] // 3, 0, size[0], size[1]))
        image.paste("blue", (size[0] * 2 // 3, size[1] // 2, size[0], size[1]))
        output = BytesIO()
        exif = Image.Exif()
        exif[270] = "metadado de teste a remover"
        if orientation is not None:
            exif[274] = orientation
        image.save(output, "JPEG", quality=95, exif=exif)
        return output.getvalue()

    def upload(self, raw=None, crop=None, client=None, **extra):
        client = client or self.client
        token = client.get(reverse("accounts:csrf")).json()["csrfToken"]
        data = {"photo": SimpleUploadedFile("original.jpg", raw or self.image(), content_type="image/jpeg"), **extra}
        if crop is not None:
            data.update(crop)
        with self.captureOnCommitCallbacks(execute=True):
            return client.post(reverse("accounts:photo-update"), data, format="multipart", HTTP_X_CSRFTOKEN=token)

    def saved_image(self, response):
        result = self.client.get(response.data["user"]["photo_url"])
        self.assertEqual(result.status_code, 200)
        image = Image.open(BytesIO(b"".join(result.streaming_content)))
        image.load()
        return image

    def test_portrait_landscape_square_and_off_center_crop_persist(self):
        for dimensions, crop in [((300, 200), (0, 0, 90)), ((200, 300), (100, 200, 100)), ((240, 240), (120, 0, 120)), ((1600, 1000), (700, 300, 600))]:
            with self.subTest(dimensions=dimensions):
                raw = self.image(dimensions)
                x, y, size = crop
                result = self.upload(raw, dict(crop_x=x, crop_y=y, crop_size=size))
                self.assertEqual(result.status_code, 200, result.data)
                image = self.saved_image(result)
                self.assertEqual(image.size, (min(512, size),) * 2)
                self.assertEqual(image.format, "JPEG")
                expected = Image.open(BytesIO(raw)).getpixel((x + size // 2, y + size // 2))
                actual = image.getpixel((image.width // 2, image.height // 2))
                self.assertLess(max(abs(a - b) for a, b in zip(actual, expected)), 12)
                self.assertFalse(image.getexif())
                url = result.data["user"]["photo_url"]
                self.assertEqual(self.client.get(reverse("accounts:me")).data["user"]["photo_url"], url)
                self.assertEqual(self.client.get(reverse("accounts:me")).data["user"]["photo_url"], url)

    def test_exif_rotation_and_mirroring_before_crop_and_metadata_removed(self):
        for orientation in range(1, 9):
            with self.subTest(orientation=orientation):
                raw = self.image((120, 80), orientation)
                oriented = ImageOps.exif_transpose(Image.open(BytesIO(raw)))
                x, y, size = oriented.width - 40, oriented.height - 40, 40
                result = self.upload(raw, dict(crop_x=x, crop_y=y, crop_size=size))
                self.assertEqual(result.status_code, 200, result.data)
                saved = self.saved_image(result)
                self.assertEqual(saved.size, (40, 40))
                self.assertFalse(saved.getexif())
                for point in [(10, 10), (30, 30)]:
                    expected = oriented.getpixel((x + point[0], y + point[1]))
                    actual = saved.getpixel(point)
                    self.assertLess(max(abs(a - b) for a, b in zip(actual, expected)), 16)

    def test_invalid_partial_outside_and_excess_zoom_preserve_previous_photo(self):
        first = self.upload()
        name = User.objects.get(pk=self.user.pk).photo.name
        contents = (self.media / name).read_bytes()
        for crop in [dict(crop_x=0), dict(crop_x=0, crop_y=0, crop_size=0), dict(crop_x=-1, crop_y=0, crop_size=100), dict(crop_x=201, crop_y=0, crop_size=100), dict(crop_x=0, crop_y=101, crop_size=100), dict(crop_x=0, crop_y=0, crop_size=201), dict(crop_x=0, crop_y=0, crop_size=49), dict(crop_x="NaN", crop_y=0, crop_size=100), dict(crop_x=0.5, crop_y=0, crop_size=100)]:
            with self.subTest(crop=crop):
                response = self.upload(crop=crop)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(User.objects.get(pk=self.user.pk).photo.name, name)
                self.assertEqual((self.media / name).read_bytes(), contents)
                self.assertEqual(len(list(self.media.rglob("*.jpg"))), 1)
        self.assertEqual(self.client.get(first.data["user"]["photo_url"]).status_code, 200)

    def test_original_is_validated_even_if_requested_crop_is_small(self):
        self.upload()
        name = User.objects.get(pk=self.user.pk).photo.name
        for raw in [b"not an image", b"x" * (3 * 1024 * 1024 + 1), self.image((4097, 1))]:
            self.assertEqual(self.upload(raw, dict(crop_x=0, crop_y=0, crop_size=1)).status_code, 400)
        self.assertEqual(User.objects.get(pk=self.user.pk).photo.name, name)

    def test_animated_image_is_rejected_with_crop(self):
        output = BytesIO()
        Image.new("RGB", (40, 40), "blue").save(output, "PNG", save_all=True, append_images=[Image.new("RGB", (40, 40), "red")])
        # Extensão aceita não substitui a conferência do conteúdo/número de frames.
        self.assertEqual(self.upload(output.getvalue(), dict(crop_x=0, crop_y=0, crop_size=40)).status_code, 400)

    def test_transparent_background_matches_editor_background(self):
        output = BytesIO()
        Image.new("RGBA", (40, 40), (255, 0, 0, 0)).save(output, "PNG")
        result = self.upload(output.getvalue(), dict(crop_x=0, crop_y=0, crop_size=40))
        saved = self.saved_image(result)
        self.assertLess(max(abs(a - b) for a, b in zip(saved.getpixel((20, 20)), (15, 23, 42))), 4)

    def test_saved_legacy_photo_can_be_reframed_without_other_user_access(self):
        legacy = self.upload()
        raw = b"".join(self.client.get(legacy.data["user"]["photo_url"]).streaming_content)
        result = self.upload(raw, dict(crop_x=0, crop_y=0, crop_size=80))
        self.assertEqual(self.saved_image(result).size, (80, 80))
        other = APIClient(enforce_csrf_checks=True)
        other.force_login(self.other)
        self.assertEqual(other.get(result.data["user"]["photo_url"]).status_code, 404)
        self.assertEqual(self.upload(crop=dict(crop_x=0, crop_y=0, crop_size=100), user_id=self.other.pk).status_code, 400)
        self.assertFalse(User.objects.get(pk=self.other.pk).photo)

    def test_crop_requires_authentication_and_real_csrf(self):
        data = {"photo": SimpleUploadedFile("original.jpg", self.image()), "crop_x": 0, "crop_y": 0, "crop_size": 100}
        self.assertEqual(self.client.post(reverse("accounts:photo-update"), data, format="multipart").status_code, 403)
        self.assertEqual(self.upload(crop=dict(crop_x=0, crop_y=0, crop_size=100), client=APIClient(enforce_csrf_checks=True)).status_code, 403)
        self.assertFalse(User.objects.get(pk=self.user.pk).photo)

    def test_failed_database_save_preserves_old_photo_and_cleans_new_file(self):
        self.upload()
        name = User.objects.get(pk=self.user.pk).photo.name
        contents = (self.media / name).read_bytes()
        with patch.object(User, "save", side_effect=RuntimeError("falha simulada")):
            response = self.upload(crop=dict(crop_x=0, crop_y=0, crop_size=100))
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("falha simulada", str(response.data))
        self.assertEqual(User.objects.get(pk=self.user.pk).photo.name, name)
        self.assertEqual((self.media / name).read_bytes(), contents)
        self.assertEqual(len(list(self.media.rglob("*.jpg"))), 1)
