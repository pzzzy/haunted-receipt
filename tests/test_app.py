import io
import uuid

from fastapi.testclient import TestClient
from PIL import Image

import app as app_module
from app import app
from config import settings


def data_url():
    buffer = io.BytesIO()
    Image.new("RGB", (320, 320), (180, 120, 90)).save(buffer, format="JPEG")
    import base64

    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def test_health():
    client = TestClient(app)
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["ok"] is True


def test_create_intake_mock():
    client = TestClient(app)
    res = client.post(
        "/api/intakes",
        json={
            "name": "Ada",
            "age": 9,
            "email": "ada@example.com",
            "zip_code": "93463",
            "favorite_costume": "witch",
            "scare_level": "Light",
            "photo_data_url": data_url(),
            "print_receipt": False,
            "force_mock_ai": True,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ticket_code"].startswith("HH-")
    assert body["receipt_image"] == ""
    assert body["hunt_url"].endswith(f"/hunt/{body['id']}")
    status = client.get(f"/api/intakes/{body['id']}/status")
    assert status.status_code == 200
    assert status.json()["processing_complete"] is True
    assert status.json()["receipt_url"].endswith("/receipt.png")
    assert status.json()["staff_notes"] == ""
    assert status.json()["house_status"] == ""
    hunt = client.get(f"/api/hunts/{body['id']}")
    assert hunt.status_code == 200
    assert hunt.json()["items"][0]["status"] == "not_started"


def test_submit_hunt_proof_mock():
    client = TestClient(app)
    create = client.post(
        "/api/intakes",
        json={
            "name": "Proofy",
            "age": 15,
            "email": "proof@example.com",
            "zip_code": "93463",
            "favorite_costume": "vampire",
            "scare_level": "NO SCARES",
            "photo_data_url": data_url(),
            "print_receipt": False,
            "force_mock_ai": True,
        },
    )
    intake_id = create.json()["id"]
    proof = client.post(
        f"/api/hunts/{intake_id}/proof",
        json={"item_index": 1, "photo_data_url": data_url()},
    )
    assert proof.status_code == 200
    assert proof.json()["passed"] is True


def test_staff_lifecycle_and_live_view():
    settings.admin_password = "test-admin"
    client = TestClient(app)
    create = client.post(
        "/api/intakes",
        json={
            "name": "Staffable",
            "age": 14,
            "email": "staff@example.com",
            "zip_code": "93463",
            "favorite_costume": "ghost",
            "scare_level": "Medium",
            "photo_data_url": data_url(),
            "print_receipt": False,
            "force_mock_ai": True,
        },
    )
    ticket = create.json()["ticket_code"]
    auth = ("admin", "test-admin")

    lookup = client.get(f"/api/staff/{ticket}", auth=auth)
    assert lookup.status_code == 200
    assert lookup.json()["house_status"] == "registered"

    checked_in = client.post(f"/api/staff/{ticket}/check-in", auth=auth)
    assert checked_in.status_code == 200
    assert checked_in.json()["house_status"] == "inside"
    assert checked_in.json()["prize_eligible"] is True

    update = client.patch(
        f"/api/staff/{ticket}",
        json={"staff_notes": "Needs no-scare escort", "scare_level": "Light"},
        auth=auth,
    )
    assert update.status_code == 200
    assert update.json()["staff_notes"] == "Needs no-scare escort"
    assert update.json()["scare_level"] == "Light"

    live = client.get("/api/ops/live", auth=auth)
    assert live.status_code == 200
    assert live.json()["counts"]["active"] >= 1

    checked_out = client.post(f"/api/staff/{ticket}/check-out", auth=auth)
    assert checked_out.status_code == 200
    assert checked_out.json()["house_status"] == "exited"


def test_checkpoint_print_accepts_messy_scanned_ticket_text():
    settings.admin_password = "test-admin"
    client = TestClient(app)
    create = client.post(
        "/api/intakes",
        json={
            "name": "Messy Scan",
            "age": 31,
            "email": "messy-scan@example.com",
            "zip_code": "93463",
            "favorite_costume": "skeleton",
            "scare_level": "Medium",
            "photo_data_url": data_url(),
            "source": "self",
            "print_receipt": False,
            "force_mock_ai": True,
        },
    )
    ticket = create.json()["ticket_code"]
    res = client.post(f"/api/checkpoint/ * {ticket.lower()} * /print", auth=("admin", "test-admin"))
    assert res.status_code == 200
    assert res.json()["ticket_code"] == ticket


def test_ticket_code_retry_avoids_existing_code(monkeypatch):
    client = TestClient(app)
    first = client.post(
        "/api/intakes",
        json={
            "name": "First Ticket",
            "age": 12,
            "email": "first-ticket@example.com",
            "zip_code": "93463",
            "favorite_costume": "witch",
            "scare_level": "Light",
            "photo_data_url": data_url(),
            "print_receipt": False,
            "force_mock_ai": True,
        },
    ).json()
    fallback = f"HH-RETRY-{uuid.uuid4().hex[:4].upper()}"
    codes = iter([first["ticket_code"], first["ticket_code"], fallback])
    monkeypatch.setattr(app_module, "make_ticket_code", lambda created_at: next(codes))

    second = client.post(
        "/api/intakes",
        json={
            "name": "Second Ticket",
            "age": 12,
            "email": "second-ticket@example.com",
            "zip_code": "93463",
            "favorite_costume": "ghost",
            "scare_level": "Light",
            "photo_data_url": data_url(),
            "print_receipt": False,
            "force_mock_ai": True,
        },
    )
    assert second.status_code == 200
    assert second.json()["ticket_code"] == fallback
