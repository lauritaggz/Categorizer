# Estado de módulos — CashAndo

Última actualización: 2026-08-02 (Sprint 0 — validación de infraestructura **VERIFIED**).

Estados permitidos: `NOT_STARTED` · `PLANNED` · `IN_PROGRESS` · `BLOCKED` · `IMPLEMENTED` · `VERIFIED`

Criterio: no marcar `IMPLEMENTED` solo porque exista una carpeta o un modelo vacío.

## Tabla de módulos

| Módulo | Estado | Documentación | Implementación | Pruebas | Dependencias | Siguiente acción |
| --- | --- | --- | --- | --- | --- | --- |
| Gobierno del repositorio | `VERIFIED` | Docs Sprint 0 + validación | Estructura y exclusiones | N/A | SoT | Mantener al cambiar alcance |
| Documentos maestros (SoT) | `VERIFIED` | PDF en `docs/source-of-truth/` | N/A | N/A | — | Versionar ante cambios |
| Frontend React | `IN_PROGRESS` | Técnica §2–3 | Shell Vite accesible en `:5173` | `npm run build` OK | API | Sprint 1: acceso |
| API FastAPI | `IN_PROGRESS` | Técnica §3 | Health + CORS; Uvicorn OK | `test_api` + curl 200 | PG, packages | Sprint 1: identidad |
| Email ingestion | `IN_PROGRESS` | Técnica §3 | Health + webhook stub | Health curl 200 | Proveedor (futuro) | Sprint 3 |
| Worker Celery | `IN_PROGRESS` | Técnica §3 | Stubs + `health.ping` | Ping Celery OK | Redis, PG | Sprint 4+ |
| Scheduler (Beat) | `IN_PROGRESS` | Técnica §3; DEC-ORG-003 | Proceso Beat reutiliza `worker.celery_app` | Proceso estable | Worker/Redis | No duplicar app Celery |
| Paquete `cashando` (modelos/DB) | `IN_PROGRESS` | Técnica §5–7 | Modelos + migración `0001` aplicada (71 tablas) | `test_metadata` | PostgreSQL | No partir aún (DEC-ORG-002) |
| Paquetes modulares | `PLANNED` | `PROJECT_STRUCTURE.md` | Carpetas reservadas | No | DEC-ORG-002 | Extraer sin romper imports |
| Parsers de cartolas | `NOT_STARTED` | Funcional + técnica | No | No | Cuentas, ingestión | Sprint 4 |
| Clasificación / reglas | `NOT_STARTED` | Funcional | No | No | Movimientos | Sprint 5 |
| Informes HTML/PDF | `NOT_STARTED` | Funcional | No | No | Períodos | Sprint 6 |
| Notificaciones | `NOT_STARTED` | Técnica | Stub | No | Worker | Sprint 6–7 |
| Facturación / pagos | `NOT_STARTED` | Funcional | Stub | No | Informes | Sprint 7 |
| Privacidad / retención | `NOT_STARTED` | Funcional | Stub | No | Storage | Sprint 8 |
| Autenticación / OTP | `NOT_STARTED` | Funcional §6 | Solo modelo físico | No | API | Sprint 1 |
| Docker Compose | `VERIFIED` | Técnica §9; `SPRINT_0_VALIDATION.md` | Stack local reproducible | Config/build/up/down | Docker | Mantener overlays |
| Migraciones Alembic | `VERIFIED` (bootstrap) | Técnica §9 | `0001` aplicada e idempotente | alembic current | Modelos | Congelar ops en Sprint 9 |
| Almacenamiento temporal | `PLANNED` | Técnica §3 | Volumen + ruta | No | Worker | Sprint 4 / 8 |
| CI (GitHub Actions) | `NOT_STARTED` | — | Carpeta reservada | No | Lint/tests | Definir workflow |
| Reverse-proxy / monitoreo | `NOT_STARTED` | — | Carpetas reservadas | No | Producción | Sprint 9 |

## Sprint 0 — estado real

| Ítem | Estado |
| --- | --- |
| Organización del monorepo | Hecho |
| Documentación de gobierno | Hecho |
| Entorno Docker local | **VERIFIED** |
| Migración inicial | **VERIFIED** |
| Pruebas existentes | **VERIFIED** (3 passed) |
| Reinicio reproducible | **VERIFIED** |
| Secretos no rastreados | **VERIFIED** (`.env` ignorado) |
| Partición `packages/cashando` | Pendiente (DEC-ORG-002) |
| Desarrollo funcional (Sprint 1+) | No iniciado |

**Veredicto Sprint 0:** `VERIFIED` — detalle en [`SPRINT_0_VALIDATION.md`](SPRINT_0_VALIDATION.md).
