# CashAndo

Sistema que recibe cartolas bancarias PDF por correo, extrae movimientos con parsers **determinísticos**, clasifica gastos con **reglas explícitas**, consolida varias cuentas e genera un informe mensual HTML y PDF.

> **CashAndo no utiliza inteligencia artificial en ninguna función del producto.**

## Fuente de verdad

- [`docs/source-of-truth/CashAndo_Especificacion_Funcional_Maestra_v0.3.pdf`](docs/source-of-truth/CashAndo_Especificacion_Funcional_Maestra_v0.3.pdf)
- [`docs/source-of-truth/CashAndo_Especificacion_Tecnica_Maestra_v0.1.pdf`](docs/source-of-truth/CashAndo_Especificacion_Tecnica_Maestra_v0.1.pdf)

Precedencia: funcional → técnica → código existente.

## Estado actual

**Sprint 0 (infraestructura y entorno local): `VERIFIED`**

Detalle: [`docs/development/SPRINT_0_VALIDATION.md`](docs/development/SPRINT_0_VALIDATION.md) · [`MODULE_STATUS.md`](docs/development/MODULE_STATUS.md)

Incluye: stack Docker reproducible, healthchecks, modelos SQLAlchemy iniciales, migración Alembic `0001` aplicada, worker/scheduler operativos en modo técnico.

**Aún no implementa:** autenticación, parsers, reglas financieras, informes, pagos ni proveedor de correo real.

## Arquitectura general

| Pieza | Rol |
| --- | --- |
| Frontend | React + TypeScript + Vite |
| API | FastAPI + Uvicorn |
| Email ingestion | FastAPI (webhooks; stub técnico) |
| Worker / scheduler | Celery + Beat (Beat reutiliza `worker.celery_app`) |
| PostgreSQL | Fuente de verdad |
| Redis | Broker temporal (**no** fuente de verdad) |

## Requisitos locales

- Docker y Docker Compose

## Seguridad y datos reales

- No uses cartolas PDF reales.
- No uses credenciales de banca en línea, PIN u OTP bancarios.
- Copia `.env.example` → `.env` con valores ficticios (`.env` está ignorado por Git).
- Fixtures solo sintéticos.

## Comandos verificados (2026-08-02)

```bash
cp .env.example .env
make up          # compose.yaml + compose.dev.yaml, up --build -d
make migrate     # alembic upgrade head (servicio api)
make test        # pytest -q en contenedor api
make lint        # ruff check services tests infra
make down        # detiene el stack
```

Equivalente:

```bash
docker compose -f compose.yaml -f compose.dev.yaml up --build -d
docker compose -f compose.yaml -f compose.dev.yaml down
```

Salud:

- API: http://localhost:8000/api/v1/health
- Email ingestion: http://localhost:8001/api/v1/health
- Frontend: http://localhost:5173

## Documentación

| Documento | Uso |
| --- | --- |
| [`SPRINT_0_VALIDATION.md`](docs/development/SPRINT_0_VALIDATION.md) | Evidencia de validación |
| [`DEFINITION_OF_DONE.md`](docs/development/DEFINITION_OF_DONE.md) | Criterios de cierre |
| [`DECISION_LOG.md`](docs/decisions/DECISION_LOG.md) | Decisiones |

## Licencia

Ver [`LICENSE`](LICENSE). La licencia formal está pendiente (DEC-ORG-005).
