"""Дополнительные проверки предельного размера изображения и неподдерживаемого формата."""

from io import BytesIO

import pytest
from model import CaptionInput
from PIL import Image
from pydantic import ValidationError


def test_png_at_pixel_limit():
    output = BytesIO()
    Image.new("RGB", (1024, 1024)).save(output, format="PNG")
    image = output.getvalue()
    assert CaptionInput(image=image).image == image


def test_gif_rejected_by_format():
    output = BytesIO()
    Image.new("RGB", (1, 1)).save(output, format="GIF")
    with pytest.raises(ValidationError, match="Only JPEG and PNG are supported"):
        CaptionInput(image=output.getvalue())
