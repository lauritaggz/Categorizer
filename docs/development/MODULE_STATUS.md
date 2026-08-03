# Estado de módulos — CashAndo

Última actualización: 2026-08-02 (Historia **1.1E** — dispatcher Outbox y envío de desarrollo).

Estados permitidos: `NOT_STARTED` · `PLANNED` · `IN_PROGRESS` · `BLOCKED` · `IMPLEMENTED` · `VERIFIED`

Criterio: no marcar `IMPLEMENTED` solo porque exista una carpeta o un modelo vacío.

## Tabla de módulos

| Módulo | Estado | Documentación | Implementación | Pruebas | Dependencias | Siguiente acción |
| --- | --- | --- | --- | --- | --- | --- |
| Gobierno del repositorio | `VERIFIED` | Docs Sprint 0 | Estructura | N/A | SoT | Mantener |
| Documentos maestros (SoT) | `VERIFIED` | PDF SoT | N/A | — | — | Versionar |
| Frontend React | `IN_PROGRESS` | Técnica §2–3 | Shell Vite | build OK | API | UI acceso |
| API FastAPI | `IN_PROGRESS` | Técnica §3 | Health + access-codes | 1.1D | PG, Redis | Proxies |
| Email ingestion | `IN_PROGRESS` | Técnica §3 | Stub | Health | — | Sprint 3 |
| Worker Celery | `IN_PROGRESS` | DEC-AUTH-018..022 | Outbox dispatch + send_notification | 1.1E | Redis, PG | Proveedor real futuro |
| Scheduler (Beat) | `IN_PROGRESS` | DEC-ORG-003 | `dispatch_outbox` cada N s | Compose | Redis | — |
| Paquete `cashando` | `IN_PROGRESS` | Técnica | Modelos + notificaciones/outbox | Unit/IT | PG | DEC-ORG-002 |
| **Historia 1.1 — solicitar código** | `IN_PROGRESS` | Plan 1.1 | **1.1A–1.1E hechas**; falta cierre integral 1.1F | Suite completa | API, worker, PG, Redis | **1.1F** |
| Autenticación / notificaciones LOGIN | `IN_PROGRESS` | DEC-AUTH-018..022 | Buzón desarrollo + HMAC + OTP Redis | `test_*_1_1e` | 1.1A–D | Verificación OTP |
| Parsers | `NOT_STARTED` | — | No | No | — | Sprint 4 |
| Clasificación | `NOT_STARTED` | — | No | No | — | Sprint 5 |
| Informes | `NOT_STARTED` | — | No | No | — | Sprint 6 |
| Notificaciones | `IN_PROGRESS` | — | Dispatch + Attempt + buzón local | 1.1E | Worker | Proveedor real |
| Facturación | `NOT_STARTED` | — | Stub | No | — | Sprint 7 |
| Privacidad | `NOT_STARTED` | — | Stub | No | — | Sprint 8 |
| Docker Compose | `VERIFIED` | Sprint 0 | Stack | OK | Docker | Mantener |
| Migraciones Alembic | `IN_PROGRESS` | — | `0001`+`0002` | Schema | Modelos | Sprint 9 |
| CI | `NOT_STARTED` | — | Reserva | No | — | Definir |

## Sprint 1 / Historia 1.1 — recorte

| Subhistoria | Estado |
| --- | --- |
| **1.1A** esquema, config, primitivas OTP | Completada |
| **1.1B** elegibilidad, cooldown, rate limiting | Completada |
| **1.1C** persistencia código + Notification/Outbox/Audit/Redis OTP | Completada |
| **1.1D** endpoint HTTP `POST /api/v1/auth/access-codes` | Completada |
| **1.1E** dispatcher Outbox + envío adaptador desarrollo | Completada (esta entrega) |

**Historia 1.1:** `IN_PROGRESS` — falta **1.1F** (integración/cierre). No `IMPLEMENTED`/`VERIFIED` hasta el cierre integral.
