from __future__ import annotations

import csv
import datetime as dt
import io
import secrets
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Request, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func
from sqlalchemy.orm import Session

from config import settings
from image_service import compare_scavenger_proof, dither_for_receipt, generate_caricature, normalize_photo
from logging_setup import log
from models import PatronIntake, ScavengerProof, SessionLocal, get_db, init_db
from receipt import image_to_data_url, make_ticket_code, print_receipt_image, render_receipt
from scavenger import haunt_title, hunt_for_scare_level, normalize_scare_level
from schemas import IntakeRequest, IntakeResponse, IntakeSummary, ProofRequest, ProofResponse, StaffUpdateRequest


init_db()
app = FastAPI(title=settings.app_name)
app.mount("/static", StaticFiles(directory=settings.base_dir / "static"), name="static")
security = HTTPBasic(auto_error=False)


def require_admin(credentials: HTTPBasicCredentials | None) -> None:
    if not settings.admin_password:
        raise HTTPException(status_code=503, detail="Admin password is not configured")
    if not credentials:
        raise HTTPException(status_code=401, detail="Admin credentials required", headers={"WWW-Authenticate": "Basic"})
    username_ok = secrets.compare_digest(credentials.username, settings.admin_username)
    password_ok = secrets.compare_digest(credentials.password, settings.admin_password)
    if not (username_ok and password_ok):
        raise HTTPException(status_code=401, detail="Invalid admin credentials", headers={"WWW-Authenticate": "Basic"})


def admin_dependency(credentials: HTTPBasicCredentials | None = Depends(security)) -> None:
    require_admin(credentials)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(settings.base_dir / "static" / "index.html")


@app.get("/self")
def self_registration() -> FileResponse:
    return FileResponse(settings.base_dir / "static" / "self.html")


@app.get("/admin")
def admin_page(_: None = Depends(admin_dependency)) -> FileResponse:
    return FileResponse(settings.base_dir / "static" / "admin.html")


@app.get("/staff")
def staff_page(_: None = Depends(admin_dependency)) -> FileResponse:
    return FileResponse(settings.base_dir / "static" / "staff.html")


@app.get("/live")
def live_page(_: None = Depends(admin_dependency)) -> FileResponse:
    return FileResponse(settings.base_dir / "static" / "live.html")


@app.get("/ca.crt")
def ca_certificate() -> FileResponse:
    path = settings.base_dir / "certs" / "rootCA.crt"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Certificate authority not generated")
    return FileResponse(path, media_type="application/x-x509-ca-cert", filename="haunted-receipt-rootCA.crt")


@app.get("/proof/{intake_id}/{item_index}")
def proof_page(intake_id: str, item_index: int) -> FileResponse:
    return FileResponse(settings.base_dir / "static" / "proof.html")


@app.get("/hunt/{intake_id}")
def hunt_page(intake_id: str) -> FileResponse:
    return FileResponse(settings.base_dir / "static" / "hunt.html")


@app.get("/api/health")
def health(db: Session = Depends(get_db)) -> dict:
    count = db.query(func.count(PatronIntake.id)).scalar() or 0
    return {
        "ok": True,
        "app": settings.app_name,
        "time": _utcnow().isoformat() + "Z",
        "intakes": count,
        "ai_model": settings.openrouter_model,
        "mock_ai": settings.mock_ai,
        "auto_print": settings.auto_print,
        "dry_run_print": settings.dry_run_print,
        "public_base_url": settings.public_base_url,
    }


@app.post("/api/intakes", response_model=IntakeResponse)
def create_intake(
    payload: IntakeRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> IntakeResponse:
    created_at = _utcnow()
    scare_level = normalize_scare_level(payload.scare_level)
    ticket_code = _new_ticket_code(db, created_at)
    hunt_items = hunt_for_scare_level(scare_level, ticket_code)
    title = haunt_title(payload.name, payload.favorite_costume)
    intake = PatronIntake(
        created_at=created_at,
        name=payload.name,
        age=payload.age,
        email=str(payload.email).lower(),
        zip_code=payload.zip_code,
        favorite_costume=payload.favorite_costume,
        scare_level=scare_level,
        marketing_consent=payload.marketing_consent,
        station=payload.station,
        source=payload.source,
        user_agent=request.headers.get("user-agent"),
        hunt_level=scare_level,
        hunt_items=hunt_items,
        haunt_title=title,
        ticket_code=ticket_code,
        ai_status="pending",
        print_status="queued" if payload.source == "self" or not payload.print_receipt else "pending",
        checkpoint_status="waiting" if payload.source == "self" else "pending",
    )
    db.add(intake)
    db.commit()
    db.refresh(intake)
    intake.hunt_items = _normalize_hunt_items(intake.id, hunt_items)

    original_path = settings.data_dir / "originals" / f"{intake.id}.jpg"
    generated_path = settings.data_dir / "generated" / f"{intake.id}.png"
    dithered_path = settings.data_dir / "dithered" / f"{intake.id}.png"
    receipt_path = settings.data_dir / "receipts" / f"{intake.id}.png"
    intake.original_photo_path = str(original_path)
    intake.generated_photo_path = str(generated_path)
    intake.dithered_photo_path = str(dithered_path)
    intake.receipt_path = str(receipt_path)
    db.commit()

    log.info(
        "intake.created id=%s ticket=%s source=%s print=%s name=%s age=%s",
        intake.id,
        ticket_code,
        payload.source,
        payload.print_receipt,
        payload.name,
        payload.age,
    )
    try:
        normalize_photo(payload.photo_data_url, original_path)
    except Exception as exc:
        intake.ai_status = "error"
        intake.ai_error = f"Could not save patron photo: {exc}"
        intake.print_status = "error"
        intake.print_message = "Photo capture failed"
        db.commit()
        log.exception("intake.photo_failed id=%s", intake.id)
        return _response_for(intake, include_image=False)

    db.commit()
    background_tasks.add_task(_process_intake, intake.id, payload.force_mock_ai, payload.print_receipt and payload.source == "kiosk")
    return _response_for(intake, include_image=False)


@app.post("/api/intakes/{intake_id}/reprint")
def reprint_intake(
    intake_id: str,
    db: Session = Depends(get_db),
    _: None = Depends(admin_dependency),
) -> dict:
    intake = _get_intake(db, intake_id)
    if not intake.receipt_path or not Path(intake.receipt_path).exists():
        raise HTTPException(status_code=404, detail="Receipt image not found")
    status, message = print_receipt_image(Path(intake.receipt_path))
    intake.print_status = status
    intake.print_message = message
    intake.checkpoint_status = "printed" if status in {"printed", "dry_run"} else intake.checkpoint_status
    intake.printed_at = _utcnow() if status in {"printed", "dry_run"} else intake.printed_at
    db.commit()
    log.info("intake.reprint id=%s print=%s", intake.id, status)
    return {"id": intake.id, "print_status": status, "print_message": message}


@app.get("/api/intakes", response_model=list[IntakeSummary])
def list_intakes(
    limit: int = 100,
    db: Session = Depends(get_db),
    _: None = Depends(admin_dependency),
) -> list[IntakeSummary]:
    rows = (
        db.query(PatronIntake)
        .order_by(PatronIntake.created_at.desc())
        .limit(min(max(limit, 1), 500))
        .all()
    )
    return [
        _summary_for(row, db)
        for row in rows
    ]


@app.get("/api/intakes/{intake_id}", response_model=IntakeResponse)
def get_intake(
    intake_id: str,
    db: Session = Depends(get_db),
    _: None = Depends(admin_dependency),
) -> IntakeResponse:
    return _response_for(_get_intake(db, intake_id), include_image=False, admin=True)


@app.get("/api/intakes/{intake_id}/status", response_model=IntakeResponse)
def intake_status(intake_id: str, db: Session = Depends(get_db)) -> IntakeResponse:
    return _response_for(_get_intake(db, intake_id), include_image=False)


@app.get("/api/intakes/{intake_id}/receipt.png")
def receipt_png(intake_id: str, db: Session = Depends(get_db)) -> FileResponse:
    intake = _get_intake(db, intake_id)
    return _file_response(intake.receipt_path, "receipt.png")


@app.get("/api/intakes/{intake_id}/dithered.png")
def dithered_png(intake_id: str, db: Session = Depends(get_db)) -> FileResponse:
    intake = _get_intake(db, intake_id)
    return _file_response(intake.dithered_photo_path, "dithered.png")


@app.get("/api/intakes/{intake_id}/generated.png")
def generated_png(intake_id: str, db: Session = Depends(get_db)) -> FileResponse:
    intake = _get_intake(db, intake_id)
    return _file_response(intake.generated_photo_path, "generated.png")


@app.get("/api/export.csv")
def export_csv(
    db: Session = Depends(get_db),
    _: None = Depends(admin_dependency),
) -> StreamingResponse:
    rows = db.query(PatronIntake).order_by(PatronIntake.created_at.desc()).all()
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(
        [
            "created_at",
            "ticket_code",
            "name",
            "age",
            "email",
            "zip_code",
            "favorite_costume",
            "scare_level",
            "marketing_consent",
            "hunt_level",
            "ai_status",
            "print_status",
            "source",
            "checkpoint_status",
            "house_status",
            "checked_in_at",
            "checked_out_at",
            "staff_notes",
            "prize_awarded_at",
        ]
    )
    for row in rows:
        writer.writerow(
            [
                row.created_at.isoformat() + "Z",
                row.ticket_code,
                row.name,
                row.age,
                row.email,
                row.zip_code,
                row.favorite_costume,
                row.scare_level,
                row.marketing_consent,
                row.hunt_level,
                row.ai_status,
                row.print_status,
                row.source,
                row.checkpoint_status,
                row.house_status,
                _iso(row.checked_in_at) or "",
                _iso(row.checked_out_at) or "",
                row.staff_notes,
                _iso(row.prize_awarded_at) or "",
            ]
        )
    stream.seek(0)
    return StreamingResponse(
        iter([stream.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="haunted_receipt_export.csv"'},
    )


@app.get("/api/stats")
def stats(
    db: Session = Depends(get_db),
    _: None = Depends(admin_dependency),
) -> dict:
    total = db.query(func.count(PatronIntake.id)).scalar() or 0
    ages = db.query(func.avg(PatronIntake.age), func.min(PatronIntake.age), func.max(PatronIntake.age)).one()
    levels = db.query(PatronIntake.hunt_level, func.count(PatronIntake.id)).group_by(PatronIntake.hunt_level).all()
    scare_levels = db.query(PatronIntake.scare_level, func.count(PatronIntake.id)).group_by(PatronIntake.scare_level).all()
    zips = (
        db.query(PatronIntake.zip_code, func.count(PatronIntake.id).label("count"))
        .group_by(PatronIntake.zip_code)
        .order_by(func.count(PatronIntake.id).desc())
        .limit(8)
        .all()
    )
    return {
        "total": total,
        "average_age": round(float(ages[0] or 0), 1),
        "youngest": ages[1],
        "oldest": ages[2],
        "levels": {level: count for level, count in levels},
        "scare_levels": {level: count for level, count in scare_levels},
        "top_zips": [{"zip_code": zip_code, "count": count} for zip_code, count in zips],
    }


@app.get("/api/ops/live")
def ops_live(
    db: Session = Depends(get_db),
    _: None = Depends(admin_dependency),
) -> dict:
    now = _utcnow()
    cutoff = now - dt.timedelta(hours=settings.ops_window_hours)
    rows = db.query(PatronIntake).order_by(PatronIntake.created_at.desc()).limit(800).all()
    rows = [
        row
        for row in rows
        if row.house_status == "inside"
        or row.created_at >= cutoff
        or (row.checked_in_at and row.checked_in_at >= cutoff)
        or (row.checked_out_at and row.checked_out_at >= cutoff)
    ]
    active = [row for row in rows if row.house_status == "inside"]
    waiting = [row for row in rows if row.house_status == "registered"]
    exited_today = [row for row in rows if row.house_status == "exited"]
    active_summaries = [_summary_for(row, db, now=now).model_dump() for row in active]
    exited_summaries = [_summary_for(row, db, now=now).model_dump() for row in exited_today]
    prize_ready = [
        row
        for row in [*active_summaries, *exited_summaries]
        if row["prize_eligible"] and row["hunt_total"] and row["hunt_passed"] >= row["hunt_total"] and not row["prize_awarded_at"]
    ]
    leaderboard = sorted(
        active_summaries,
        key=lambda row: (row["hunt_passed"], -(row["time_inside_seconds"] or 0)),
        reverse=True,
    )[:12]
    return {
        "time": now.isoformat() + "Z",
        "counts": {
            "active": len(active),
            "waiting": len(waiting),
            "exited": len(exited_today),
            "prize_ready": len(prize_ready),
        },
        "active": active_summaries,
        "leaderboard": leaderboard,
        "prize_ready": prize_ready[:20],
        "recent": [_summary_for(row, db, now=now).model_dump() for row in rows[:30]],
    }


@app.get("/api/staff/{ticket_code}")
def staff_lookup(
    ticket_code: str,
    db: Session = Depends(get_db),
    _: None = Depends(admin_dependency),
) -> dict:
    intake = _get_intake_by_ticket(db, ticket_code)
    return _staff_payload(intake, db)


@app.post("/api/staff/{ticket_code}/check-in")
def staff_check_in(
    ticket_code: str,
    db: Session = Depends(get_db),
    _: None = Depends(admin_dependency),
) -> dict:
    intake = _get_intake_by_ticket(db, ticket_code)
    now = _utcnow()
    if not intake.checked_in_at:
        intake.checked_in_at = now
    intake.checked_out_at = None
    intake.house_status = "inside"
    db.commit()
    log.info("staff.check_in ticket=%s id=%s", ticket_code, intake.id)
    return _staff_payload(intake, db)


@app.post("/api/staff/{ticket_code}/check-out")
def staff_check_out(
    ticket_code: str,
    db: Session = Depends(get_db),
    _: None = Depends(admin_dependency),
) -> dict:
    intake = _get_intake_by_ticket(db, ticket_code)
    intake.checked_out_at = _utcnow()
    intake.house_status = "exited"
    db.commit()
    log.info("staff.check_out ticket=%s id=%s", ticket_code, intake.id)
    return _staff_payload(intake, db)


@app.patch("/api/staff/{ticket_code}")
def staff_update(
    ticket_code: str,
    payload: StaffUpdateRequest,
    db: Session = Depends(get_db),
    _: None = Depends(admin_dependency),
) -> dict:
    intake = _get_intake_by_ticket(db, ticket_code)
    rerender = False
    if payload.staff_notes is not None:
        intake.staff_notes = payload.staff_notes.strip()
    if payload.scare_level is not None:
        new_level = normalize_scare_level(payload.scare_level)
        if new_level != intake.scare_level:
            intake.scare_level = new_level
            intake.hunt_level = new_level
            intake.hunt_items = _normalize_hunt_items(intake.id, hunt_for_scare_level(new_level, intake.ticket_code))
            rerender = True
    if payload.prize_awarded is not None:
        intake.prize_awarded_at = _utcnow() if payload.prize_awarded else None
    db.commit()
    if rerender and intake.dithered_photo_path and intake.receipt_path and Path(intake.dithered_photo_path).exists():
        render_receipt(
            output_path=Path(intake.receipt_path),
            name=intake.name,
            costume=intake.favorite_costume,
            haunt_title=intake.haunt_title,
            ticket_code=intake.ticket_code,
            scare_level=intake.scare_level,
            hunt_level=intake.hunt_level,
            hunt_items=_normalize_hunt_items(intake.id, intake.hunt_items or []),
            hunt_url=_hunt_url(intake.id),
            dithered_photo_path=Path(intake.dithered_photo_path),
            created_at=intake.created_at,
        )
    log.info("staff.update ticket=%s id=%s rerender=%s", ticket_code, intake.id, rerender)
    return _staff_payload(intake, db)


@app.post("/api/checkpoint/{ticket_code}/print")
def checkpoint_print(
    ticket_code: str,
    db: Session = Depends(get_db),
    _: None = Depends(admin_dependency),
) -> dict:
    intake = _get_intake_by_ticket(db, ticket_code)
    if not intake.receipt_path or not Path(intake.receipt_path).exists():
        raise HTTPException(status_code=409, detail="Receipt is not ready yet")
    status, message = print_receipt_image(Path(intake.receipt_path))
    intake.print_status = status
    intake.print_message = message
    intake.checkpoint_status = "printed" if status in {"printed", "dry_run"} else "print_error"
    intake.printed_at = _utcnow() if status in {"printed", "dry_run"} else intake.printed_at
    db.commit()
    log.info("checkpoint.print ticket=%s id=%s print=%s", intake.ticket_code, intake.id, status)
    return {"id": intake.id, "ticket_code": intake.ticket_code, "print_status": status, "print_message": message}


@app.get("/api/proofs/{intake_id}/{item_index}")
def proof_target(intake_id: str, item_index: int, db: Session = Depends(get_db)) -> dict:
    intake = _get_intake(db, intake_id)
    item = _hunt_item(intake, item_index)
    latest = (
        db.query(ScavengerProof)
        .filter(ScavengerProof.intake_id == intake.id, ScavengerProof.item_index == item_index)
        .order_by(ScavengerProof.created_at.desc())
        .first()
    )
    return {
        "intake_id": intake.id,
        "item_index": item_index,
        "patron": intake.haunt_title,
        "item_title": item["title"],
        "item_description": item["description"],
        "latest_status": latest.status if latest else "not_started",
        "latest_message": latest.ai_response if latest else "",
    }


@app.post("/api/proofs/{intake_id}/{item_index}", response_model=ProofResponse)
def submit_proof(intake_id: str, item_index: int, payload: ProofRequest, db: Session = Depends(get_db)) -> ProofResponse:
    return _submit_proof(intake_id, item_index, payload.photo_data_url, db)


@app.get("/api/hunts/{intake_id}")
def hunt_progress(intake_id: str, db: Session = Depends(get_db)) -> dict:
    intake = _get_intake(db, intake_id)
    items = _normalize_hunt_items(intake.id, intake.hunt_items or [])
    latest_by_index = _latest_proofs_by_index(db, intake.id)
    return {
        "intake_id": intake.id,
        "patron": intake.haunt_title,
        "scare_level": intake.scare_level,
        "ticket_code": intake.ticket_code,
        "items": [
            {
                **item,
                "index": index,
                "status": latest_by_index.get(index).status if latest_by_index.get(index) else "not_started",
                "confidence": latest_by_index.get(index).confidence if latest_by_index.get(index) else None,
                "message": latest_by_index.get(index).ai_response if latest_by_index.get(index) else "",
            }
            for index, item in enumerate(items, start=1)
        ],
    }


@app.post("/api/hunts/{intake_id}/proof", response_model=ProofResponse)
def submit_hunt_proof(intake_id: str, payload: ProofRequest, db: Session = Depends(get_db)) -> ProofResponse:
    if not payload.item_index:
        raise HTTPException(status_code=422, detail="item_index is required")
    return _submit_proof(intake_id, payload.item_index, payload.photo_data_url, db)


def _submit_proof(intake_id: str, item_index: int, photo_data_url: str, db: Session) -> ProofResponse:
    intake = _get_intake(db, intake_id)
    item = _hunt_item(intake, item_index)
    proof = ScavengerProof(
        intake_id=intake.id,
        item_index=item_index,
        item_title=item["title"],
        item_description=item["description"],
        status="pending",
    )
    db.add(proof)
    db.commit()
    db.refresh(proof)
    photo_path = settings.data_dir / "proofs" / f"{intake.id}-{item_index}-{proof.id}.jpg"
    proof.photo_path = str(photo_path)
    try:
        normalize_photo(photo_data_url, photo_path, max_side=1200)
        result = compare_scavenger_proof(photo_path, item["title"], item["description"])
        proof.status = "passed" if result["passed"] else "failed"
        proof.confidence = result["confidence"]
        proof.ai_model = result["model"]
        proof.ai_response = result["message"]
        proof.ai_error = None
    except Exception as exc:
        log.exception("proof.failed intake=%s item=%s", intake.id, item_index)
        proof.status = "error"
        proof.confidence = 0
        proof.ai_error = str(exc)
        proof.ai_response = "Proof check failed. Please ask a host for help."
    db.commit()
    return ProofResponse(
        status=proof.status,
        passed=proof.status == "passed",
        confidence=proof.confidence or 0,
        message=proof.ai_response or "Try again with a clearer photo.",
        item_title=proof.item_title,
    )


@app.get("/api/logs")
def logs(_: None = Depends(admin_dependency)) -> Response:
    path = settings.log_dir / "haunted_receipt.log"
    if not path.exists():
        return Response("", media_type="text/plain")
    lines = path.read_text(errors="replace").splitlines()
    return Response("\n".join(lines[-settings.debug_log_tail :]), media_type="text/plain")


def _process_intake(intake_id: str, force_mock_ai: bool, print_now: bool) -> None:
    db = SessionLocal()
    try:
        intake = _get_intake(db, intake_id)
        original_path = Path(intake.original_photo_path or "")
        generated_path = Path(intake.generated_photo_path or "")
        dithered_path = Path(intake.dithered_photo_path or "")
        receipt_path = Path(intake.receipt_path or "")
        log.info("intake.process.start id=%s source=%s print_now=%s", intake.id, intake.source, print_now)
        try:
            model = generate_caricature(
                original_path,
                generated_path,
                intake.name,
                intake.favorite_costume,
                force_mock=force_mock_ai,
            )
            intake.ai_model = model
            intake.ai_status = "complete"
            intake.ai_error = None
        except Exception as exc:
            log.exception("ai.failed id=%s", intake.id)
            intake.ai_model = "fallback/local"
            intake.ai_status = "fallback"
            intake.ai_error = str(exc)
            from image_service import generate_mock_caricature

            generate_mock_caricature(original_path, generated_path, intake.name, intake.favorite_costume)

        dither_for_receipt(generated_path, dithered_path)
        render_receipt(
            output_path=receipt_path,
            name=intake.name,
            costume=intake.favorite_costume,
            haunt_title=intake.haunt_title,
            ticket_code=intake.ticket_code,
            scare_level=intake.scare_level,
            hunt_level=intake.hunt_level,
            hunt_items=_normalize_hunt_items(intake.id, intake.hunt_items or []),
            hunt_url=_hunt_url(intake.id),
            dithered_photo_path=dithered_path,
            created_at=intake.created_at,
        )

        if settings.auto_print and print_now:
            status, message = print_receipt_image(receipt_path)
        elif intake.source == "self":
            status, message = "queued", "Queued for checkpoint printing"
        else:
            status, message = "skipped", "Printing disabled for this intake"
        intake.print_status = status
        intake.print_message = message
        if status in {"printed", "dry_run"}:
            intake.checkpoint_status = "printed"
            intake.printed_at = _utcnow()
        elif intake.source == "self":
            intake.checkpoint_status = "waiting"
        db.commit()
        log.info("intake.complete id=%s ai=%s print=%s", intake.id, intake.ai_status, intake.print_status)
    except Exception:
        log.exception("intake.process.crashed id=%s", intake_id)
    finally:
        db.close()


def _response_for(intake: PatronIntake, include_image: bool = True, admin: bool = False) -> IntakeResponse:
    receipt_path = Path(intake.receipt_path) if intake.receipt_path else None
    receipt_ready = bool(receipt_path and receipt_path.exists())
    db = SessionLocal()
    try:
        progress = _hunt_progress_counts(db, intake.id, len(_normalize_hunt_items(intake.id, intake.hunt_items or [])))
    finally:
        db.close()
    return IntakeResponse(
        id=intake.id,
        ticket_code=intake.ticket_code,
        haunt_title=intake.haunt_title,
        scare_level=intake.scare_level,
        hunt_level=intake.hunt_level,
        hunt_items=_normalize_hunt_items(intake.id, intake.hunt_items or []),
        hunt_url=_hunt_url(intake.id),
        ai_status=intake.ai_status,
        ai_error=intake.ai_error,
        print_status=intake.print_status,
        print_message=intake.print_message,
        source=intake.source,
        checkpoint_status=intake.checkpoint_status,
        house_status=intake.house_status if admin else "",
        checked_in_at=_iso(intake.checked_in_at) if admin else None,
        checked_out_at=_iso(intake.checked_out_at) if admin else None,
        time_inside_seconds=_time_inside_seconds(intake) if admin else None,
        staff_notes=(intake.staff_notes or "") if admin else "",
        hunt_passed=progress["passed"],
        hunt_total=progress["total"],
        prize_eligible=(intake.age <= 14) if admin else False,
        prize_awarded_at=_iso(intake.prize_awarded_at) if admin else None,
        processing_complete=receipt_ready,
        generated_photo_url=f"/api/intakes/{intake.id}/generated.png",
        dithered_photo_url=f"/api/intakes/{intake.id}/dithered.png",
        receipt_url=f"/api/intakes/{intake.id}/receipt.png",
        receipt_image=image_to_data_url(receipt_path) if include_image and receipt_ready and receipt_path else "",
    )


def _get_intake(db: Session, intake_id: str) -> PatronIntake:
    intake = db.query(PatronIntake).filter(PatronIntake.id == intake_id).first()
    if not intake:
        raise HTTPException(status_code=404, detail="Intake not found")
    return intake


def _get_intake_by_ticket(db: Session, ticket_code: str) -> PatronIntake:
    clean = _normalize_ticket_code(ticket_code)
    intake = db.query(PatronIntake).filter(PatronIntake.ticket_code == clean).first()
    if not intake:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return intake


def _normalize_ticket_code(ticket_code: str) -> str:
    return "".join(ch for ch in ticket_code.strip().upper() if ch.isalnum() or ch == "-")


def _new_ticket_code(db: Session, created_at: dt.datetime) -> str:
    for _ in range(20):
        ticket_code = make_ticket_code(created_at)
        exists = db.query(PatronIntake.id).filter(PatronIntake.ticket_code == ticket_code).first()
        if not exists:
            return ticket_code
    raise HTTPException(status_code=503, detail="Could not allocate a unique ticket code")


def _summary_for(row: PatronIntake, db: Session, now: dt.datetime | None = None) -> IntakeSummary:
    items = _normalize_hunt_items(row.id, row.hunt_items or [])
    progress = _hunt_progress_counts(db, row.id, len(items))
    return IntakeSummary(
        id=row.id,
        created_at=row.created_at.isoformat() + "Z",
        name=row.name,
        age=row.age,
        email=row.email,
        zip_code=row.zip_code,
        favorite_costume=row.favorite_costume,
        scare_level=row.scare_level,
        hunt_level=row.hunt_level,
        ticket_code=row.ticket_code,
        ai_status=row.ai_status,
        print_status=row.print_status,
        source=row.source,
        checkpoint_status=row.checkpoint_status,
        house_status=row.house_status,
        checked_in_at=_iso(row.checked_in_at),
        checked_out_at=_iso(row.checked_out_at),
        time_inside_seconds=_time_inside_seconds(row, now=now),
        staff_notes=row.staff_notes or "",
        hunt_passed=progress["passed"],
        hunt_total=progress["total"],
        prize_eligible=row.age <= 14,
        prize_awarded_at=_iso(row.prize_awarded_at),
    )


def _staff_payload(intake: PatronIntake, db: Session) -> dict:
    items = _normalize_hunt_items(intake.id, intake.hunt_items or [])
    latest_by_index = _latest_proofs_by_index(db, intake.id)
    summary = _summary_for(intake, db).model_dump()
    summary.update(
        {
            "marketing_consent": intake.marketing_consent,
            "station": intake.station,
            "haunt_title": intake.haunt_title,
            "receipt_url": f"/api/intakes/{intake.id}/receipt.png",
            "generated_photo_url": f"/api/intakes/{intake.id}/generated.png",
            "dithered_photo_url": f"/api/intakes/{intake.id}/dithered.png",
            "hunt_items": [
                {
                    **item,
                    "index": index,
                    "status": latest_by_index.get(index).status if latest_by_index.get(index) else "not_started",
                    "confidence": latest_by_index.get(index).confidence if latest_by_index.get(index) else None,
                    "message": latest_by_index.get(index).ai_response if latest_by_index.get(index) else "",
                }
                for index, item in enumerate(items, start=1)
            ],
        }
    )
    return summary


def _hunt_progress_counts(db: Session, intake_id: str, total: int) -> dict:
    latest = _latest_proofs_by_index(db, intake_id)
    passed = sum(1 for proof in latest.values() if proof.status == "passed")
    attempted = sum(1 for proof in latest.values() if proof.status in {"passed", "failed", "error"})
    return {"passed": passed, "attempted": attempted, "total": total}


def _time_inside_seconds(row: PatronIntake, now: dt.datetime | None = None) -> int | None:
    if not row.checked_in_at:
        return None
    end = row.checked_out_at or now or _utcnow()
    return max(0, int((end - row.checked_in_at).total_seconds()))


def _iso(value: dt.datetime | None) -> str | None:
    return value.isoformat() + "Z" if value else None


def _hunt_item(intake: PatronIntake, item_index: int) -> dict:
    items = _normalize_hunt_items(intake.id, intake.hunt_items or [])
    if item_index < 1 or item_index > len(items):
        raise HTTPException(status_code=404, detail="Scavenger item not found")
    return items[item_index - 1]


def _normalize_hunt_items(intake_id: str, items: list) -> list[dict]:
    normalized = []
    for index, item in enumerate(items, start=1):
        if isinstance(item, dict):
            title = str(item.get("title") or item.get("name") or "")
            description = str(item.get("description") or title)
        else:
            title = str(item)
            description = title
        normalized.append({"title": title, "description": description})
    return normalized


def _hunt_url(intake_id: str) -> str:
    return f"{settings.public_base_url}/hunt/{intake_id}"


def _latest_proofs_by_index(db: Session, intake_id: str) -> dict[int, ScavengerProof]:
    rows = (
        db.query(ScavengerProof)
        .filter(ScavengerProof.intake_id == intake_id)
        .order_by(ScavengerProof.created_at.desc())
        .all()
    )
    latest = {}
    for row in rows:
        latest.setdefault(row.item_index, row)
    return latest


def _file_response(path: str | None, filename: str) -> FileResponse:
    if not path or not Path(path).exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(path, media_type="image/png", filename=filename)


def _utcnow() -> dt.datetime:
    return dt.datetime.now(dt.UTC).replace(tzinfo=None)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host=settings.host, port=settings.port, reload=False)
