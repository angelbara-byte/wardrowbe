from io import BytesIO

import pytest
from PIL import Image

from app.models.user import User
from app.services.image_service import ImageService

ORIENTATION_TAG = 0x0112
GREEN = (10, 200, 30)


def _jpeg_bytes_with_orientation(
    orientation: int, size: tuple[int, int] = (400, 600), color=GREEN
) -> bytes:
    """Build a JPEG whose raw pixel buffer is `size` but is tagged with an
    EXIF Orientation that tells viewers to rotate it, mimicking a phone photo."""
    img = Image.new("RGB", size, color)
    buf = BytesIO()
    exif = img.getexif()
    exif[ORIENTATION_TAG] = orientation
    img.save(buf, format="JPEG", exif=exif)
    return buf.getvalue()


class TestExifOrientationOnUpload:
    @pytest.mark.asyncio
    async def test_process_and_store_applies_exif_rotation(self, test_user: User):
        svc = ImageService()
        data = _jpeg_bytes_with_orientation(6, size=(400, 600))

        paths = await svc.process_and_store(
            user_id=test_user.id, image_data=data, original_filename="test.jpg"
        )

        for size_name in ("image_path", "medium_path", "thumbnail_path"):
            stored = Image.open(svc.get_image_path(paths[size_name]))
            # Orientation 6 means the raw buffer is rotated 90deg from the
            # intended display, so a correct fix swaps width and height.
            assert stored.size[0] > stored.size[1], size_name
            # No leftover rotation hint, so downstream viewers don't rotate again.
            assert stored.getexif().get(ORIENTATION_TAG, 1) == 1, size_name

    @pytest.mark.asyncio
    async def test_process_and_store_leaves_normal_orientation_untouched(self, test_user: User):
        svc = ImageService()
        data = _jpeg_bytes_with_orientation(1, size=(600, 400))

        paths = await svc.process_and_store(
            user_id=test_user.id, image_data=data, original_filename="test.jpg"
        )

        stored = Image.open(svc.get_image_path(paths["image_path"]))
        assert stored.size == (600, 400)
