# Estado de módulos — CashAndo

Última actualización: 2026-08-02 (Historia **1.1C** — persistencia transaccional OTP).

Estados permitidos: `NOT_STARTED` · `PLANNED` · `IN_PROGRESS` · `BLOCKED` · `IMPLEMENTED` · `VERIFIED`

Criterio: no marcar `IMPLEMENTED` solo porque exista una carpeta o un modelo vacío.

## Tabla de módulos

| Módulo | Estado | Documentación | Implementación | Pruebas | Dependencias | Siguiente acción |
| --- | --- | --- | --- | --- | --- | --- |
| Gobierno del repositorio | `VERIFIED` | Docs Sprint 0 | Estructura | N/A | SoT | Mantener |
| Documentos maestros (SoT) | `VERIFIED` | PDF SoT | N/A | — | — | Versionar |
| Frontend React | `IN_PROGRESS` | Técnica §2–3 | Shell Vite | build OK | API | UI acceso |
| API FastAPI | `IN_PROGRESS` | Técnica §3 | Health + CORS | `test_api` | PG | Endpoint solicitar código |
| Email ingestion | `IN_PROGRESS` | Técnica §3 | Stub | Health | — | Sprint 3 |
| Worker Celery | `IN_PROGRESS` | Técnica §3 | Stubs | Ping | Redis | Dispatch/notificaciones |
| Scheduler (Beat) | `IN_PROGRESS` | DEC-ORG-003 | Beat→worker app | Estable | Redis | — |
| Paquete `cashando` | `IN_PROGRESS` | Técnica | Modelos + `0001`/`0002` | Metadata | PG | DEC-ORG-002 |
| **Historia 1.1 — solicitar código** | `IN_PROGRESS` | Plan 1.1 | **1.1A+1.1B+1.1C hechas**; faltan endpoint, dispatch y envío | Unit + integración PG/Redis | API, PG, Redis | Endpoint + outbox dispatch |
| Autenticación / persistencia LOGIN | `IN_PROGRESS` | DEC-AUTH-009..013 | Persistencia OTP + Notification + Outbox + Audit | `test_persist_access_code_1_1c` | 1.1A/B | Endpoint HTTP |
| Parsers | `NOT_STARTED` | — | No | No | — | Sprint 4 |
| Clasificación | `NOT_STARTED` | — | No | No | — | Sprint 5 |
| Informes | `NOT_STARTED` | — | No | No | — | Sprint 6 |
| Notificaciones | `IN_PROGRESS` | — | Entidad + outbox PENDING (sin envío) | Integración 1.1C | Worker | Dispatch + Attempt |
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
| **1.1C** persistencia código + Notification/Outbox/Audit/Redis OTP | Completada (esta entrega) |

**Historia 1.1:** `IN_PROGRESS` — faltan endpoint HTTP, dispatch Outbox y envío de correo. No `IMPLEMENTED`/`VERIFIED` hasta el flujo HTTP completo.
