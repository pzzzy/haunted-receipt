# Haunted Receipt

Open-source patron intake, receipt printing, staff scanning, and scavenger-hunt operations for small haunted houses, Halloween trails, charity haunts, school events, and local pop-up attractions.

Haunted Receipt turns a guest check-in into a souvenir: patrons enter basic details, capture or upload a photo, receive a themed thermal receipt with a barcode/QR code, and can complete scare-level scavenger hunt tasks. Staff get protected admin, scan, live operations, export, and reprint tools.

## Features

- Browser kiosk for patron intake with webcam capture and upload fallback.
- Mobile self-registration flow for line-busting QR registration.
- AI or mock-AI portrait generation through OpenRouter-compatible models.
- Local thermal receipt rendering with QR codes, barcodes, scare symbols, and hunt clues.
- ESC/POS USB printer support with dry-run mode for development and rehearsals.
- Staff scan page for door check-in/check-out, reprints, notes, scare-level changes, and prize marking.
- Live operations board showing current inside/waiting/exited counts, prize-ready guests, and hunt progress.
- Scavenger hunt proof upload and AI/mock validation.
- CSV export for authorized operators.
- SQLite by default for simple local deployments.

## Privacy and safety notes

This project can collect names, ages, emails, zip codes, photos, staff notes, and attendance timestamps. Treat deployments as systems containing patron PII.

Recommended operating practices:

- Obtain consent before collecting photos or email addresses.
- Use `HAUNTED_MOCK_AI=true` for demos, rehearsals, and environments where photos should not be sent to an AI provider.
- Set `HAUNTED_ADMIN_PASSWORD` before exposing staff/admin routes.
- Do not commit `.env`, database files, logs, generated receipts, certificates, or patron uploads.
- Delete or archive event data according to your organization's retention policy.

## Quickstart

```bash
git clone https://github.com/pzzzy/haunted-receipt.git
cd haunted-receipt
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
HAUNTED_DRY_RUN_PRINT=true HAUNTED_MOCK_AI=true HAUNTED_ADMIN_PASSWORD=dev-admin uvicorn app:app --host 127.0.0.1 --port 8088
```

Open:

- Kiosk: `http://127.0.0.1:8088/`
- Mobile self-registration: `http://127.0.0.1:8088/self`
- Staff scan: `http://127.0.0.1:8088/staff`
- Live board: `http://127.0.0.1:8088/live`
- Admin/checkpoint: `http://127.0.0.1:8088/admin`

Admin/staff/live routes use HTTP Basic Auth. The default username is `admin`; set the password with `HAUNTED_ADMIN_PASSWORD`.

## Configuration

Copy `.env.example` to `.env` and adjust values.

Important variables:

- `HAUNTED_ADMIN_USERNAME` / `HAUNTED_ADMIN_PASSWORD`: staff/admin credentials.
- `HAUNTED_MOCK_AI`: when `true`, avoids external AI calls and uses local mock output.
- `OPENROUTER_API_KEY`: optional key for real AI portrait/proof generation.
- `HAUNTED_PUBLIC_BASE_URL`: URL embedded in patron QR codes.
- `HAUNTED_DRY_RUN_PRINT`: when `true`, render receipts without sending USB printer data.
- `HAUNTED_AUTO_PRINT`: when `true`, kiosk-created receipts can print automatically.
- `HAUNTED_DATA_DIR` and `HAUNTED_LOG_DIR`: where generated private event data is stored.

See the guides in `docs/` for staff and operator workflows.

## Thermal printer notes

The app uses `python-escpos`/USB ESC/POS printer settings. Keep `HAUNTED_DRY_RUN_PRINT=true` until you have verified the printer IDs, endpoints, paper, and output quality.

For public examples, use documentation hostnames such as `example.local` or `127.0.0.1`; do not publish private venue hostnames or device names.

## Development

Run tests:

```bash
python -m pytest -q
```

Compile check:

```bash
python -m compileall .
```

Local development helper:

```bash
./scripts/run_dev.sh
```

## Deployment guidance

For a real event, plan for:

- Multiple intake devices or QR self-registration.
- Dry-run rehearsals before connecting printers.
- A dedicated network for staff/admin devices.
- A backup/export process for SQLite data.
- AI fail-open behavior so admission does not depend on image-provider latency.
- A printer queue/pool if operating multiple printers at high volume.

Example systemd unit files are in `deploy/systemd/` and intentionally use generic paths/hosts.

## Security

Please report security issues privately. See `SECURITY.md`.

## License

MIT. See `LICENSE`.
