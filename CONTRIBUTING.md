# Contributing

Thanks for your interest in Haunted Receipt.

## Development setup

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
HAUNTED_MOCK_AI=true HAUNTED_DRY_RUN_PRINT=true HAUNTED_ADMIN_PASSWORD=dev-password uvicorn app:app --reload --port 8088
```

## Quality checks

Before opening a pull request, run:

```bash
python -m compileall .
python -m pytest -q
```

## Privacy rules

Never commit:

- `.env` files or real API keys.
- Patron names, emails, photos, uploaded proof images, generated receipts, databases, or logs.
- Private hostnames, device names, SSH usernames, IP addresses, certificates, or printer credentials.
- Real event exports or screenshots containing attendee data.

Use mock data and documentation hostnames such as `example.local` or `127.0.0.1`.

## Pull request guidance

- Keep changes focused.
- Include tests for behavior changes when practical.
- Update docs for workflow, configuration, or security changes.
- Avoid making AI calls or printing to physical hardware during automated tests.
