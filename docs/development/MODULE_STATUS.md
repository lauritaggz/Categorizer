# Estado de módulos — CashAndo

Última actualización: 2026-08-02 (Historia **1.1A** — esquema/config/primitivas OTP).

Estados permitidos: `NOT_STARTED` · `PLANNED` · `IN_PROGRESS` · `BLOCKED` · `IMPLEMENTED` · `VERIFIED`

Criterio: no marcar `IMPLEMENTED` solo porque exista una carpeta o un modelo vacío.

## Tabla de módulos

| Módulo | Estado | Documentación | Implementación | Pruebas | Dependencias | Siguiente acción |
| --- | --- | --- | --- | --- | --- | --- |
| Gobierno del repositorio | `VERIFIED` | Docs Sprint 0 + validación | Estructura y exclusiones | N/A | SoT | Mantener al cambiar alcance |
| Documentos maestros (SoT) | `VERIFIED` | PDF en `docs/source-of-truth/` | N/A | N/A | — | Versionar ante cambios |
| Frontend React | `IN_PROGRESS` | Técnica §2–3 | Shell Vite | `npm run build` OK | API | Sprint 1 UI acceso |
| API FastAPI | `IN_PROGRESS` | Técnica §3 | Health + CORS | `test_api` | PG, packages | 1.1B: caso de uso + endpoint |
| Email ingestion | `IN_PROGRESS` | Técnica §3 | Health + webhook stub | Health OK | Proveedor (futuro) | Sprint 3 |
| Worker Celery | `IN_PROGRESS` | Técnica §3 | Stubs + `health.ping` | Ping OK | Redis, PG | Notificaciones reales (post 1.1A) |
| Scheduler (Beat) | `IN_PROGRESS` | Técnica §3; DEC-ORG-003 | Beat reutiliza `worker.celery_app` | Estable | Worker/Redis | — |
| Paquete `cashando` (modelos/DB) | `IN_PROGRESS` | Técnica §5–7 | Modelos + `0001` + `0002` AccessCode | Metadata + schema 0002 | PostgreSQL | DEC-ORG-002 |
| **Historia 1.1 — solicitar código de acceso** | `IN_PROGRESS` | Plan 1.1 aprobado | **1.1A hecha**; faltan caso de uso, endpoint, Redis OTP, outbox y envío | Unitarias OTP/normalización/settings + schema 0002 | API, PG | Continuar **1.1B** (no iniciado) |
| Autenticación / OTP (primitivas) | `IN_PROGRESS` | DEC-AUTH-001..003 | HMAC-SHA256, generación, verify, normalize, config | `tests/unit/test_otp*` etc. | Settings pepper | 1.1B |
| Parsers de cartolas | `NOT_STARTED` | Funcional + técnica | No | No | Cuentas | Sprint 4 |
| Clasificación / reglas | `NOT_STARTED` | Funcional | No | No | Movimientos | Sprint 5 |
| Informes HTML/PDF | `NOT_STARTED` | Funcional | No | No | Períodos | Sprint 6 |
| Notificaciones | `NOT_STARTED` | Técnica | Stub | No | Worker | Tras 1.1A |
| Facturación / pagos | `NOT_STARTED` | Funcional | Stub | No | Informes | Sprint 7 |
| Privacidad / retención | `NOT_STARTED` | Funcional | Stub | No | Storage | Sprint 8 |
| Docker Compose | `VERIFIED` | `SPRINT_0_VALIDATION.md` | Stack local | Config/build/up | Docker | Mantener |
| Migraciones Alembic | `IN_PROGRESS` | Técnica §9 | `0001` + `0002` AccessCode | Schema tests | Modelos | Congelar ops en Sprint 9 |
| Almacenamiento temporal | `PLANNED` | Técnica §3 | Volumen + ruta | No | Worker | Sprint 4 / 8 |
| CI (GitHub Actions) | `NOT_STARTED` | — | Carpeta reservada | No | Lint/tests | Definir workflow |
| Reverse-proxy / monitoreo | `NOT_STARTED` | — | Carpetas reservadas | No | Producción | Sprint 9 |

## Sprint 1 / Historia 1.1 — recorte

| Subhistoria | Estado |
| --- | --- |
| **1.1A** esquema, config, primitivas OTP | Completada (esta entrega) |
| 1.1B caso de uso + Redis RL/OTP + endpoint | No iniciado |
| 1.1C outbox + worker + adaptador dev | No iniciado |

**Veredicto Sprint 0:** `VERIFIED` — [`SPRINT_0_VALIDATION.md`](SPRINT_0_VALIDATION.md).

**Historia 1.1:** `IN_PROGRESS` — no marcar `IMPLEMENTED`/`VERIFIED` hasta endpoint + flujo completo.
