from __future__ import annotations

import base64
import datetime as dt
import io
import random
import time
from pathlib import Path

import qrcode
from PIL import Image, ImageDraw, ImageFont, ImageOps

from config import settings
from logging_setup import log


PAPER = 255
INK = 0


def _font(size: int, bold: bool = False, mono: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = []
    if mono:
        candidates.extend([
            "/System/Library/Fonts/Supplemental/Courier New Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Courier New.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        ])
    candidates.extend([
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ])
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _center(draw: ImageDraw.ImageDraw, y: int, text: str, font, fill=INK, width: int | None = None) -> int:
    width = width or settings.receipt_width
    bbox = draw.textbbox((0, 0), text, font=font)
    draw.text(((width - (bbox[2] - bbox[0])) // 2, y), text, font=font, fill=fill)
    return y + (bbox[3] - bbox[1]) + 8


def _right(draw: ImageDraw.ImageDraw, x_right: int, y: int, text: str, font, fill=INK) -> None:
    bbox = draw.textbbox((0, 0), text, font=font)
    draw.text((x_right - (bbox[2] - bbox[0]), y), text, font=font, fill=fill)


def _text_width(draw: ImageDraw.ImageDraw, text: str, font) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    return bbox[2] - bbox[0]


def _line_height(draw: ImageDraw.ImageDraw, font) -> int:
    bbox = draw.textbbox((0, 0), "Ag", font=font)
    return bbox[3] - bbox[1]


def _wrapped(draw: ImageDraw.ImageDraw, x: int, y: int, text: str, font, max_width: int, line_gap: int = 4) -> int:
    words = str(text).split()
    if not words:
        return y
    lines: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if _text_width(draw, candidate, font) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    for line in lines:
        draw.text((x, y), line, font=font, fill=INK)
        y += _line_height(draw, font) + line_gap
    return y


def _scaled_font(text: str, size: int, max_width: int, bold: bool = True, mono: bool = False):
    probe = Image.new("L", (1, 1), PAPER)
    draw = ImageDraw.Draw(probe)
    while size > 18:
        font = _font(size, bold=bold, mono=mono)
        bbox = draw.textbbox((0, 0), text, font=font)
        if bbox[2] - bbox[0] <= max_width:
            return font
        size -= 2
    return _font(size, bold=bold, mono=mono)


def make_ticket_code(created_at: dt.datetime | None = None) -> str:
    stamp = (created_at or dt.datetime.now(dt.UTC)).strftime("%j%H%M")
    alphabet = "0123456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    suffix = "".join(random.SystemRandom().choice(alphabet) for _ in range(4))
    return f"HH-{stamp}-{suffix}"


def render_receipt(
    *,
    output_path: Path,
    name: str,
    costume: str,
    haunt_title: str,
    ticket_code: str,
    scare_level: str,
    hunt_level: str,
    hunt_items: list[dict],
    hunt_url: str,
    dithered_photo_path: Path,
    created_at: dt.datetime | None = None,
) -> Image.Image:
    width = settings.receipt_width
    img = Image.new("L", (width, 6200), PAPER)
    draw = ImageDraw.Draw(img)
    y = 0
    pad = 22

    font_tiny = _font(18, mono=True)
    font_small = _font(22)
    font_small_bold = _font(22, bold=True)
    font_body = _font(25)
    font_body_bold = _font(27, bold=True)
    font_symbol = _font(78, bold=True)
    font_big = _scaled_font(haunt_title.upper(), 54, width - 36, bold=True)
    font_mono = _font(20, mono=True)

    draw.rectangle([0, 0, width, 86], fill=INK)
    y = _center(draw, 14, "COMMUNITY HAUNTED HOUSE", font_body_bold, fill=PAPER)
    y = 100

    y = _center(draw, y, "STAFF SCAN", font_tiny)
    barcode = generate_code39(ticket_code, width=width - 72, height=54)
    img.paste(barcode, ((width - barcode.width) // 2, y))
    y += barcode.height + 4
    y = _center(draw, y, ticket_code, font_mono)
    draw.line([pad, y + 4, width - pad, y + 4], fill=INK, width=2)
    y += 20

    y = _center(draw, y, haunt_title.upper(), font_big)
    y = _center(draw, y, "OFFICIAL HAUNTED RECEIPT", font_tiny)
    draw.line([pad, y + 8, width - pad, y + 8], fill=INK, width=3)
    y += 24

    timestamp = (created_at or dt.datetime.now(dt.UTC)).strftime("%b %d, %Y  %I:%M %p")
    y = _center(draw, y, f"{timestamp.upper()}  |  {ticket_code}", font_tiny)
    y += 8

    photo = Image.open(dithered_photo_path).convert("1")
    framed_w = min(photo.width + 24, width - 84)
    x = (width - framed_w) // 2
    draw.rectangle([x, y, x + framed_w, y + framed_w], outline=INK, width=4)
    img.paste(photo, (x + 12, y + 12))
    y += framed_w + 18

    draw.rectangle([0, y, width, y + 48], fill=INK)
    _center(draw, y + 10, "SCARE LEVEL", font_small_bold, fill=PAPER)
    y += 66
    symbol, label = scare_symbol(scare_level)
    badge_h = 124
    draw.rectangle([pad, y, width - pad, y + badge_h], outline=INK, width=4)
    draw.rectangle([pad + 10, y + 10, pad + 148, y + badge_h - 10], fill=INK)
    _center(draw, y + 30, symbol, font_symbol, fill=PAPER, width=pad * 2 + 136)
    draw.text((pad + 172, y + 24), label.upper(), font=font_body_bold, fill=INK)
    y = _wrapped(draw, pad + 172, y + 62, "Show this symbol to house staff before entering.", font_small, max_width=width - pad * 2 - 172, line_gap=5)
    y = max(y + 18, y - 62 + badge_h + 18)

    draw.rectangle([0, y, width, y + 48], fill=INK)
    _center(draw, y + 10, "SCAVENGER PROOF HUNT", font_small_bold, fill=PAPER)
    y += 66
    for index, item in enumerate(hunt_items, start=1):
        title = _item_value(item, "title")
        description = _item_value(item, "description")
        draw.rectangle([pad, y + 6, pad + 20, y + 26], outline=INK, width=2)
        draw.text((pad + 34, y), f"{index}.", font=font_body_bold, fill=INK)
        text_x = pad + 76
        max_text = width - text_x - pad
        y = _wrapped(draw, text_x, y, title, font_body_bold, max_width=max_text, line_gap=5)
        y = _wrapped(draw, text_x, y, description, font_small, max_width=max_text, line_gap=5)
        y += 14

    y += 8
    draw.line([pad, y, width - pad, y], fill=INK, width=2)
    y += 18
    y = _wrapped(
        draw,
        pad,
        y,
        "Proof rule: scan the hunt code, choose an item, take a clear photo of the exact object, and keep trying until the house approves it.",
        font_body,
        max_width=width - pad * 2,
        line_gap=6,
    )
    y += 14

    qr = generate_qr(hunt_url, size=178)
    qr_x = (width - qr.width) // 2
    draw.rectangle([qr_x - 10, y - 10, qr_x + qr.width + 10, y + qr.height + 10], outline=INK, width=3)
    img.paste(qr, (qr_x, y))
    y += qr.height + 18
    y = _center(draw, y, "SCAN FOR HUNT PROGRESS", font_small_bold)
    y = _center(draw, y, ticket_code, font_tiny)
    y += 14

    for stripe in range(8):
        x0 = pad + stripe * 66
        draw.line([x0, y, x0 + 32, y + 24], fill=INK, width=3)
    y += 42
    y = _center(draw, y, "RETURN TO THE LOBBY FOR PROOF-OF-SURVIVAL", font_tiny)
    y = _center(draw, y, "HAUNTEDRECEIPT.EXAMPLE", font_tiny)
    y += 14
    draw.rectangle([0, y, width, y + 16], fill=INK)
    y += 16

    final = img.crop((0, 0, width, y)).convert("1")
    final = ImageOps.expand(final, border=(0, 0, 0, 24), fill=1)
    final.save(output_path, format="PNG")
    return final


def route_for_level(level: str) -> str:
    normalized = (level or "Medium").upper()
    if normalized == "NO SCARES":
        return "Gentle route. Find friendly props, take proof photos, and skip scare-heavy rooms."
    if normalized == "LIGHT":
        return "Lantern route. Light scares, clear object clues, and simple photo proof checkpoints."
    if normalized == "MEDIUM":
        return "Main route. Watch the rooms closely and submit proof for each distinct object."
    if normalized == "HIGH":
        return "Full route. Objects are more hidden; take steady proof photos before moving on."
    return "Insane route. Clues are tiny, strange, and easy to miss. Photograph only the exact object."


def scare_symbol(level: str) -> tuple[str, str]:
    normalized = (level or "Medium").upper()
    if normalized == "NO SCARES":
        return "0", "No Scares"
    if normalized == "LIGHT":
        return "I", "Light"
    if normalized == "MEDIUM":
        return "II", "Medium"
    if normalized == "HIGH":
        return "III", "High"
    return "!!!", "Insane"


CODE39 = {
    "0": "nnnwwnwnn",
    "1": "wnnwnnnnw",
    "2": "nnwwnnnnw",
    "3": "wnwwnnnnn",
    "4": "nnnwwnnnw",
    "5": "wnnwwnnnn",
    "6": "nnwwwnnnn",
    "7": "nnnwnnwnw",
    "8": "wnnwnnwnn",
    "9": "nnwwnnwnn",
    "A": "wnnnnwnnw",
    "B": "nnwnnwnnw",
    "C": "wnwnnwnnn",
    "D": "nnnnwwnnw",
    "E": "wnnnwwnnn",
    "F": "nnwnwwnnn",
    "G": "nnnnnwwnw",
    "H": "wnnnnwwnn",
    "I": "nnwnnwwnn",
    "J": "nnnnwwwnn",
    "K": "wnnnnnnww",
    "L": "nnwnnnnww",
    "M": "wnwnnnnwn",
    "N": "nnnnwnnww",
    "O": "wnnnwnnwn",
    "P": "nnwnwnnwn",
    "Q": "nnnnnnwww",
    "R": "wnnnnnwwn",
    "S": "nnwnnnwwn",
    "T": "nnnnwnwwn",
    "U": "wwnnnnnnw",
    "V": "nwwnnnnnw",
    "W": "wwwnnnnnn",
    "X": "nwnnwnnnw",
    "Y": "wwnnwnnnn",
    "Z": "nwwnwnnnn",
    "-": "nwnnnnwnw",
    ".": "wwnnnnwnn",
    " ": "nwwnnnwnn",
    "$": "nwnwnwnnn",
    "/": "nwnwnnnwn",
    "+": "nwnnnwnwn",
    "%": "nnnwnwnwn",
    "*": "nwnnwnwnn",
}


def generate_code39(data: str, width: int, height: int) -> Image.Image:
    clean = "".join(ch for ch in data.upper() if ch in CODE39 and ch != "*")
    encoded = f"*{clean}*"
    narrow = 2
    wide = 5
    gap = narrow
    total = 0
    for char in encoded:
        total += sum(wide if part == "w" else narrow for part in CODE39[char]) + gap
    scale = max(1, min(3, width // max(total, 1)))
    narrow *= scale
    wide *= scale
    gap *= scale
    total = 0
    for char in encoded:
        total += sum(wide if part == "w" else narrow for part in CODE39[char]) + gap
    barcode = Image.new("L", (min(width, total), height), PAPER)
    draw = ImageDraw.Draw(barcode)
    x = 0
    for char in encoded:
        pattern = CODE39[char]
        for index, part in enumerate(pattern):
            bar_width = wide if part == "w" else narrow
            if index % 2 == 0:
                draw.rectangle([x, 0, min(x + bar_width - 1, barcode.width - 1), height], fill=INK)
            x += bar_width
            if x >= barcode.width:
                break
        x += gap
        if x >= barcode.width:
            break
    return barcode.convert("1")


def generate_qr(data: str, size: int = 126) -> Image.Image:
    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=4, border=1)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("1")
    return img.resize((size, size), Image.Resampling.NEAREST)


def _item_value(item: dict | str, key: str) -> str:
    if isinstance(item, dict):
        return str(item.get(key) or "")
    if key == "title":
        return str(item)
    return ""


def image_to_data_url(path: Path) -> str:
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def _compile_escpos_payload(receipt_img: Image.Image) -> bytes:
    from escpos.printer import Dummy

    dummy = Dummy()
    dummy.hw("INIT")
    dummy._raw(b"\x1b\x74\x00")
    for top in range(0, receipt_img.height, settings.printer_chunk_height):
        chunk = receipt_img.crop((0, top, receipt_img.width, min(top + settings.printer_chunk_height, receipt_img.height)))
        dummy.image(chunk)
    dummy.text("\n\n\n\n\n")
    dummy.cut()
    return dummy.output


def print_receipt_image(receipt_path: Path) -> tuple[str, str]:
    if settings.dry_run_print:
        log.info("print.dry_run path=%s", receipt_path)
        return "dry_run", "Dry-run print completed"
    try:
        import usb.core
        from escpos.printer import Usb

        dev = usb.core.find(idVendor=settings.printer_vendor_id, idProduct=settings.printer_product_id)
        if dev is None:
            return "not_found", "USB printer not found"

        with Image.open(receipt_path) as img:
            payload = _compile_escpos_payload(img.convert("1"))
        printer = Usb(
            settings.printer_vendor_id,
            settings.printer_product_id,
            in_ep=settings.printer_in_ep,
            out_ep=settings.printer_out_ep,
        )
        initial = payload[:8192]
        if initial:
            printer._raw(initial)
            time.sleep(0.05)
        for offset in range(8192, len(payload), 2048):
            printer._raw(payload[offset : offset + 2048])
            time.sleep(0.012)
        printer.close()
        return "printed", "Receipt printed successfully"
    except Exception as exc:
        log.exception("print.failed path=%s", receipt_path)
        return "failed", str(exc)
