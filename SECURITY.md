# Security Policy

## Supported versions

This repository is published as an open-source event-system prototype. Use the latest `main` branch for fixes unless formal releases are introduced.

## Reporting a vulnerability

Please do not open public issues containing exploitable security details, secrets, patron data, or private venue/network information.

If you find a security issue, contact the repository owner privately through GitHub or another trusted channel. Include:

- A concise description of the issue.
- Impact and affected routes/components.
- Minimal reproduction steps using mock data.
- Whether the issue could expose patron PII, photos, credentials, event attendance, or printer/network access.

## Deployment responsibilities

Operators are responsible for production hardening, including:

- Setting a strong `HAUNTED_ADMIN_PASSWORD`.
- Running staff/admin pages over HTTPS on untrusted networks.
- Keeping `.env`, logs, generated data, SQLite databases, certificates, and printer credentials out of git.
- Obtaining appropriate consent before collecting photos or emails.
- Reviewing the AI provider's privacy terms before sending patron photos to external services.
- Applying a patron-data retention/deletion policy after each event.

## Public demo mode

For demos, screenshots, tests, and public examples, use:

```bash
HAUNTED_MOCK_AI=true
HAUNTED_DRY_RUN_PRINT=true
```

These settings avoid external AI calls and avoid sending data to a physical printer.
