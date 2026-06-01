import datetime as dt

from PIL import Image

from image_service import dither_for_receipt
from receipt import render_receipt


def test_dither_and_receipt_render(tmp_path):
    generated = tmp_path / "generated.png"
    dithered = tmp_path / "dithered.png"
    receipt = tmp_path / "receipt.png"

    img = Image.new("RGB", (700, 700), (240, 160, 80))
    img.save(generated)
    dither_for_receipt(generated, dithered, width=384)

    result = render_receipt(
        output_path=receipt,
        name="Test Patron",
        costume="ghost pirate",
        haunt_title="Test the Ghost Pirate",
        ticket_code="HH-001-999",
        scare_level="Medium",
        hunt_level="Medium",
        hunt_items=[
            {"title": "The raven holding a key", "description": "A raven prop with a key."},
            {"title": "The red candle beside the skull", "description": "A red candle placed near a skull prop."},
        ],
        hunt_url="http://localhost:8088/hunt/test",
        dithered_photo_path=dithered,
        created_at=dt.datetime(2026, 10, 31, 19, 0),
    )

    assert receipt.exists()
    assert result.width == 576
    assert result.height > 900
