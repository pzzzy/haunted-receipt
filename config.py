from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


class Settings:
    app_name = "Haunted Receipt Kiosk"
    base_dir = BASE_DIR
    data_dir = Path(os.getenv("HAUNTED_DATA_DIR", BASE_DIR / "data"))
    log_dir = Path(os.getenv("HAUNTED_LOG_DIR", BASE_DIR / "logs"))
    database_url = os.getenv("HAUNTED_DATABASE_URL", f"sqlite:///{data_dir / 'haunted_receipt.db'}")

    openrouter_api_key = os.getenv("OPENROUTER_API_KEY", "")
    openrouter_model = os.getenv("HAUNTED_IMAGE_MODEL", "google/gemini-2.5-flash-image")
    openrouter_proof_model = os.getenv("HAUNTED_PROOF_MODEL", "google/gemini-2.5-flash")
    openrouter_site_url = os.getenv("HAUNTED_SITE_URL", "http://127.0.0.1:8088")
    openrouter_app_title = os.getenv("HAUNTED_APP_TITLE", app_name)
    public_base_url = os.getenv("HAUNTED_PUBLIC_BASE_URL", "http://127.0.0.1:8088").rstrip("/")
    mock_ai = _bool("HAUNTED_MOCK_AI", False)
    admin_username = os.getenv("HAUNTED_ADMIN_USERNAME", "admin")
    admin_password = os.getenv("HAUNTED_ADMIN_PASSWORD", "")

    auto_print = _bool("HAUNTED_AUTO_PRINT", True)
    dry_run_print = _bool("HAUNTED_DRY_RUN_PRINT", False)
    printer_vendor_id = int(os.getenv("HAUNTED_PRINTER_VENDOR_ID", "0x0483"), 16)
    printer_product_id = int(os.getenv("HAUNTED_PRINTER_PRODUCT_ID", "0x5720"), 16)
    printer_in_ep = int(os.getenv("HAUNTED_PRINTER_IN_EP", "0x81"), 16)
    printer_out_ep = int(os.getenv("HAUNTED_PRINTER_OUT_EP", "0x03"), 16)
    printer_chunk_height = _int("HAUNTED_PRINTER_CHUNK_HEIGHT", 240)

    receipt_width = _int("HAUNTED_RECEIPT_WIDTH", 576)
    ops_window_hours = _int("HAUNTED_OPS_WINDOW_HOURS", 14)
    host = os.getenv("HAUNTED_HOST", "0.0.0.0")
    port = _int("HAUNTED_PORT", 8088)
    debug_log_tail = _int("HAUNTED_LOG_TAIL_LINES", 240)


settings = Settings()


for directory in (
    settings.data_dir,
    settings.log_dir,
    settings.data_dir / "originals",
    settings.data_dir / "generated",
    settings.data_dir / "dithered",
    settings.data_dir / "receipts",
    settings.data_dir / "proofs",
):
    directory.mkdir(parents=True, exist_ok=True)
