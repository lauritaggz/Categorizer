# Validation report

Validated on 2026-08-01.

## Automated checks

- Python compilation: passed for `packages`, `services`, `tests`, and `scripts`.
- Pytest: 3 tests passed.
- SQLAlchemy metadata import: passed.
- Physical schema: 70 tables.
- PostgreSQL DDL export: passed (`schema.sql`, 2,182 lines).
- FastAPI health test: passed.

## Document checks

- DOCX rendered through LibreOffice using the official render workflow.
- PDF output: 39 pages.
- Every rendered page reviewed for clipping, overlap, missing glyphs, table breakage, and footer consistency.
- Final footer corrected and re-rendered.

## Not executed in this environment

- Docker Compose runtime startup.
- Alembic migration against a live PostgreSQL container.
- Celery worker execution with a live Redis instance.

Those checks require a Docker runtime and are the first local-development verification steps.
