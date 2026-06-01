from __future__ import annotations

import base64
import io
import json
import re
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageStat

from config import settings
from logging_setup import log


DATA_URL_RE = re.compile(r"^data:(image/(?:jpeg|png|webp));base64,(.+)$")


class ImageServiceError(RuntimeError):
    pass


def decode_data_url(data_url: str) -> tuple[str, bytes]:
    match = DATA_URL_RE.match(data_url)
    if not match:
        raise ImageServiceError("Invalid image data URL")
    mime, payload = match.groups()
    try:
        return mime, base64.b64decode(payload, validate=True)
    except Exception as exc:
        raise ImageServiceError("Could not decode image data") from exc


def normalize_photo(data_url: str, output_path: Path, max_side: int = 900) -> None:
    _, raw = decode_data_url(data_url)
    with Image.open(io.BytesIO(raw)) as img:
        img = img.convert("RGB")
        img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        img.save(output_path, format="JPEG", quality=88, optimize=True)


def _data_url_from_path(path: Path) -> str:
    raw = path.read_bytes()
    return "data:image/jpeg;base64," + base64.b64encode(raw).decode("ascii")


def _extract_image_data_url(result: dict) -> str | None:
    choices = result.get("choices") or []
    for choice in choices:
        message = choice.get("message") or {}
        for image in message.get("images") or []:
            image_url = image.get("image_url") or image.get("imageUrl") or {}
            url = image_url.get("url")
            if isinstance(url, str) and url.startswith("data:image/"):
                return url
    return None


def generate_mock_caricature(original_path: Path, output_path: Path, name: str, costume: str) -> None:
    with Image.open(original_path) as img:
        img = img.convert("RGB")
        img = img.resize((768, 768), Image.Resampling.LANCZOS)
        img = ImageEnhance.Contrast(img).enhance(1.35)
        img = ImageEnhance.Color(img).enhance(0.45)
        img = img.filter(ImageFilter.UnsharpMask(radius=2, percent=180, threshold=3))

        overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        draw.ellipse([70, 58, 238, 196], outline=(245, 119, 42, 255), width=10)
        draw.polygon([(620, 118), (700, 52), (728, 158)], fill=(122, 167, 75, 230))
        if _image_variance(img) < 80:
            draw.ellipse([232, 178, 536, 558], fill=(232, 184, 132, 210), outline=(20, 20, 20, 255), width=8)
            draw.ellipse([312, 318, 346, 352], fill=(20, 20, 20, 255))
            draw.ellipse([426, 318, 460, 352], fill=(20, 20, 20, 255))
            draw.arc([322, 376, 450, 470], 10, 170, fill=(20, 20, 20, 255), width=8)
            draw.polygon([(230, 210), (384, 40), (536, 210)], fill=(52, 36, 77, 230), outline=(20, 20, 20, 255))
            draw.rectangle([248, 206, 520, 242], fill=(52, 36, 77, 240), outline=(20, 20, 20, 255), width=5)
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        img.save(output_path, format="PNG", optimize=True)


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def generate_openrouter_caricature(original_path: Path, output_path: Path, name: str, costume: str) -> None:
    if not settings.openrouter_api_key:
        raise ImageServiceError("OPENROUTER_API_KEY is not configured")

    prompt = (
        "Perform an image-to-image edit of the provided patron webcam photo, not a replacement portrait. "
        f"Make the same person into a family-friendly comedic Halloween caricature dressed as: {costume}. "
        "Preserve identity very strongly: keep the patron's face shape, eye spacing, nose, mouth, skin tone, "
        "hairline/hair style, facial hair, glasses, expression, camera angle, and pose recognizable. "
        "Only exaggerate features gently and add costume clothing, accessories, and a simple haunted backdrop. "
        "Do not invent a generic character, do not change age, gender presentation, or ethnicity, and do not "
        "cover the face with a mask unless the original face remains visible. Use a centered bust portrait, "
        "bold high-contrast vintage haunted-house poster style, no gore, no scary violence, no text, and "
        "clear shapes that survive small black-and-white thermal dithering."
    )
    payload = {
        "model": settings.openrouter_model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": _data_url_from_path(original_path)}},
                ],
            }
        ],
        "modalities": ["image", "text"],
        "image_config": {"aspect_ratio": "1:1"},
        "stream": False,
    }
    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": settings.openrouter_site_url,
        "X-Title": settings.openrouter_app_title,
    }
    log.debug("openrouter.request model=%s patron=%s costume=%s", settings.openrouter_model, name, costume)
    response = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers=headers,
        json=payload,
        timeout=120,
    )
    if response.status_code >= 400:
        raise ImageServiceError(f"OpenRouter HTTP {response.status_code}: {response.text[:500]}")

    data_url = _extract_image_data_url(response.json())
    if not data_url:
        raise ImageServiceError("OpenRouter response did not include an image")
    _, raw = decode_data_url(data_url)
    with Image.open(io.BytesIO(raw)) as img:
        img.convert("RGB").save(output_path, format="PNG", optimize=True)
    validate_generated_image(output_path)


def generate_caricature(original_path: Path, output_path: Path, name: str, costume: str, force_mock: bool = False) -> str:
    if settings.mock_ai or force_mock:
        generate_mock_caricature(original_path, output_path, name, costume)
        validate_generated_image(output_path)
        return "mock/local-caricature"
    generate_openrouter_caricature(original_path, output_path, name, costume)
    return settings.openrouter_model


def dither_for_receipt(input_path: Path, output_path: Path, width: int = 384) -> None:
    with Image.open(input_path) as img:
        if img.width < 128 or img.height < 128:
            raise ImageServiceError("Generated image is too small to print")
        img = img.convert("L")
        side = min(img.width, img.height)
        left = (img.width - side) // 2
        top = (img.height - side) // 2
        img = img.crop((left, top, left + side, top + side))
        img = ImageEnhance.Contrast(img).enhance(1.45)
        img = ImageEnhance.Sharpness(img).enhance(1.6)
        img = img.resize((width, width), Image.Resampling.LANCZOS)
        img = img.convert("1", dither=Image.Dither.FLOYDSTEINBERG)
        img.save(output_path, format="PNG")


def validate_generated_image(path: Path) -> None:
    try:
        with Image.open(path) as img:
            img.verify()
        with Image.open(path) as img:
            if img.width < 128 or img.height < 128:
                raise ImageServiceError("Generated image is too small")
            if _image_variance(img.convert("RGB")) < 18:
                raise ImageServiceError("Generated image appears blank or corrupted")
    except ImageServiceError:
        raise
    except Exception as exc:
        raise ImageServiceError("Generated image could not be opened") from exc


def _image_variance(img: Image.Image) -> float:
    stat = ImageStat.Stat(img.convert("L"))
    return float(stat.var[0] if stat.var else 0)


def png_data_url(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def compare_scavenger_proof(photo_path: Path, item_title: str, item_description: str, force_mock: bool = False) -> dict:
    if settings.mock_ai or force_mock:
        return {
            "passed": True,
            "confidence": 82,
            "message": "Mock proof accepted.",
            "model": "mock/local-proof",
            "raw": "mock",
        }
    if not settings.openrouter_api_key:
        raise ImageServiceError("OPENROUTER_API_KEY is not configured")

    prompt = (
        "You are checking a haunted house scavenger hunt proof photo. "
        "Return ONLY compact JSON with keys passed (boolean), confidence (0-100), and message (short sentence). "
        f"The target item is: {item_title}. Details: {item_description}. "
        "Pass only if the photo clearly contains this specific object or a very close match. "
        "Fail if the photo is unclear, unrelated, or only contains generic Halloween decor."
    )
    payload = {
        "model": settings.openrouter_proof_model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": _data_url_from_path(photo_path)}},
                ],
            }
        ],
        "stream": False,
        "temperature": 0,
    }
    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": settings.openrouter_site_url,
        "X-Title": settings.openrouter_app_title,
    }
    response = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers=headers,
        json=payload,
        timeout=60,
    )
    if response.status_code >= 400:
        raise ImageServiceError(f"OpenRouter proof HTTP {response.status_code}: {response.text[:500]}")
    result = response.json()
    content = ((result.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
    parsed = _parse_jsonish(content)
    confidence = max(0, min(100, int(parsed.get("confidence", 0) or 0)))
    passed = bool(parsed.get("passed")) and confidence >= 65
    return {
        "passed": passed,
        "confidence": confidence,
        "message": str(parsed.get("message") or ("Proof accepted." if passed else "Try again with a clearer photo."))[:180],
        "model": settings.openrouter_proof_model,
        "raw": content[:1000],
    }


def _parse_jsonish(content: str) -> dict:
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", content, re.S)
        if not match:
            return {"passed": False, "confidence": 0, "message": "Could not read proof response."}
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return {"passed": False, "confidence": 0, "message": "Could not read proof response."}
