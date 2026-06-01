# Haunted Receipt Admin Guide

## Purpose

Haunted Receipt runs patron intake, receipt printing, staff scan-in/scan-out, scavenger hunt proof tracking, and mailing-list export for Community Haunted House.

## URLs

- Kiosk: `/`
- Mobile self-registration: `/self`
- Staff scan: `/staff`
- Live operations board: `/live`
- Admin/checkpoint console: `/admin`
- Health check: `/api/health`

If you expose patron QR links publicly, set `HAUNTED_PUBLIC_BASE_URL` to the stable HTTPS hostname guests can reach.

## Authentication

Admin, staff, live, export, logs, and print endpoints use HTTP Basic Auth.

Configured environment variables:

- `HAUNTED_ADMIN_USERNAME`, default `admin`
- `HAUNTED_ADMIN_PASSWORD`, required for protected routes

Do not publish the admin password in patron-facing signage.

## Admin Console

Open `/admin` from a laptop or tablet.

The console shows:

- Total intakes and age statistics
- Recent patron table
- Source: kiosk or self-registration
- Patron name, age, email, zip, scare level
- Time inside, if checked in
- Hunt progress
- AI/print/house status
- System log tail

Use the ticket lookup box to enter or scan the staff barcode value from the top of a receipt. The patron detail panel lets you:

- Check a patron in
- Check a patron out
- Print or reprint the receipt
- Change scare level
- Add staff notes
- Mark a youth prize as awarded

Changing scare level regenerates that patron's hunt items and receipt when the dithered photo is available.

## Staff Scan And Live View

Use `/staff` for door staff and prize desk phones. It is camera-first and works best over HTTPS. Staff can scan the linear barcode at the top of the receipt, then check patrons in/out and see notes/hunt progress.

Use `/live` as the single-pane operations view. It shows:

- Count currently inside
- Waiting/registered count within the operations window
- Exited count
- Prize-ready count
- Active patrons with time inside
- Active scavenger hunt leaderboard
- Youth prize queue

The operations window defaults to `HAUNTED_OPS_WINDOW_HOURS=14`.

## Printing

Kiosk submissions print automatically when:

- `HAUNTED_AUTO_PRINT=true`
- `HAUNTED_DRY_RUN_PRINT=false`
- The printer is connected and recognized

Self-registration submissions are queued. Staff print them from `/admin` or `/staff` after the patron reaches the checkpoint.

Useful health fields:

- `auto_print`: whether the app will attempt printing
- `dry_run_print`: whether printing is simulated
- `mock_ai`: whether AI image generation is simulated

## Data And Export

SQLite stores patron records and hunt proof records. Export CSV from `/admin` or `GET /api/export.csv` with admin credentials.

Export includes:

- Name, age, email, zip
- Costume, scare level
- Marketing consent
- AI and print status
- Source
- Check-in/check-out status
- Staff notes
- Prize awarded timestamp

## Monitoring

Basic checks on the Pi:

```bash
curl http://127.0.0.1:8088/api/health
systemctl is-active haunted-receipt-dev.service haunted-receipt-https.service
free -h
df -h /
journalctl -u haunted-receipt-dev.service -n 80 --no-pager
tail -80 /opt/haunted-receipt/logs/haunted_receipt.log
```

Small single-board computers can work for demos and small events; watch memory, disk, and swap during heavy image-processing bursts.

## Cloudflare Tunnel

For public phone access, use a stable HTTPS hostname such as a named tunnel, reverse proxy, or hosted deployment, then set:

```bash
HAUNTED_PUBLIC_BASE_URL=https://haunt.example.com
```

Restart Haunted Receipt after changing it.

## End-Of-Night Checklist

1. Confirm `/live` has no unexpected patrons still inside.
2. Scan out any patrons who left without being scanned out.
3. Export CSV from `/admin`.
4. Check logs for AI, print, or proof failures.
5. Confirm printer paper and USB connection for the next run.
