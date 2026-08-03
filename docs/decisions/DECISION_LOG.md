# Registro de decisiones — CashAndo

Solo se registran decisiones visibles en los documentos maestros o en el repositorio. No se inventan decisiones nuevas de producto.

Estados: `accepted` · `pending` · `superseded`

| ID | Fecha | Decisión | Motivo | Impacto | Documento de respaldo | Estado |
| --- | --- | --- | --- | --- | --- | --- |
| DEC-TEC-001 | 2026-08-01 | Frontend React 19 + TypeScript + Vite | Stack declarado para la interfaz web | `apps/frontend` | Especificación Técnica Maestra v0.1 §2 | `accepted` |
| DEC-TEC-002 | 2026-08-01 | API FastAPI con Uvicorn | API HTTP del producto | `services/api` | Técnica v0.1 §2–3 | `accepted` |
| DEC-TEC-003 | 2026-08-01 | PostgreSQL como fuente de verdad | Estado funcional, financiero, auditoría y outbox | Persistencia y migraciones | Técnica v0.1 §2–3, §7 | `accepted` |
| DEC-TEC-004 | 2026-08-01 | SQLAlchemy 2 + Alembic | ORM y evolución de esquema | `packages/cashando`, `migrations/` | Técnica v0.1 §2, §9 | `accepted` |
| DEC-TEC-005 | 2026-08-01 | Celery + Redis como broker temporal | Trabajos asíncronos; Redis reconstruible | worker, scheduler, Redis | Técnica v0.1 §2–4, §7.13 | `accepted` |
| DEC-TEC-006 | 2026-08-01 | Monorepo con servicios contenerizados (no microservicios puros en MVP) | Independencia de procesos con DB compartida | Compose y estructura | Técnica v0.1 §2 | `accepted` |
| DEC-TEC-007 | 2026-08-01 | Procesamiento determinístico; CashAndo no utiliza IA | Principio de producto | Parsers, reglas, informes | Técnica v0.1 §2, §7.14; Funcional v0.3 | `accepted` |
| DEC-TEC-008 | 2026-08-01 | PDF de cartolas solo en almacenamiento temporal con retención | Privacidad y minimización | `storage/temporary`, worker | Técnica v0.1 §3, §5.3 | `accepted` |
| DEC-TEC-009 | 2026-08-01 | Acceso sin contraseña tradicional (OTP) | Modelo de identidad del producto | Sprint 1 | Funcional v0.3 §6; Técnica §5.1 | `accepted` |
| DEC-TEC-010 | 2026-08-01 | Propiedad de escritura por servicio (api / email-ingestion / workers / scheduler) | Límites de responsabilidad | Servicios | Técnica v0.1 §8 | `accepted` |
| DEC-TEC-011 | 2026-08-01 | Migración `0001` bootstrap desde metadata; congelar antes de producción | Velocidad inicial vs. control productivo | `migrations/` | Técnica v0.1 §9; README starter | `accepted` |
| DEC-ORG-001 | 2026-08-02 | Documentos maestros viven solo en `docs/source-of-truth/` | Evitar copias en `public/` o raíz | Docs, frontend | Organización Sprint 0 | `accepted` |
| DEC-ORG-002 | 2026-08-02 | Mantener temporalmente `packages/cashando` monolítico | Partir rompería imports del starter | Paquetes modulares | `PROJECT_STRUCTURE.md` | `pending` |
| DEC-ORG-003 | 2026-08-02 | Scheduler como proceso separado que **reutiliza** `services.worker.app.celery_app` (sin duplicar app Celery) | Coherente con el starter; Beat y worker comparten schedule/tareas | `compose.yaml`, `services/scheduler` | Técnica §3; validación Sprint 0 | `accepted` |
| DEC-ORG-004 | 2026-08-02 | ZIP del starter ignorado por Git; se conserva en disco sin usarlo en builds | No es código activo; no eliminar sin respaldo | `.gitignore` | Validación Sprint 0 | `accepted` |
| DEC-ORG-005 | 2026-08-02 | Licencia formal pendiente; `LICENSE` solo documenta el pendiente (sin permisos OSS) | Evitar declarar redistribución sin decisión | `LICENSE` | Validación Sprint 0 | `pending` |
| DEC-ORG-006 | 2026-08-02 | Modelos físicos extensos vs. lógica de producto aún no implementada | Esquema bootstrap ≠ producto terminado | Alcance de sprints | Técnica §5; starter | `pending` |
| DEC-INF-001 | 2026-08-02 | Mount de PostgreSQL 18 en `/var/lib/postgresql` (no `.../data`) | Imagen oficial PG 18+ | `compose.yaml` | Docker Hub postgres; `SPRINT_0_VALIDATION.md` | `accepted` |
| DEC-INF-002 | 2026-08-02 | Añadir `httpx` solo en extras `dev` | Requerido por `TestClient` / Starlette para pytest | `pyproject.toml` | Validación Sprint 0 | `accepted` |
| DEC-INF-003 | 2026-08-02 | Tarea técnica `health.ping` y rutas Beat hacia cola `maintenance` | Worker no escuchaba cola default; ping no modifica datos | `services/worker` | Validación Sprint 0 | `accepted` |
| DEC-AUTH-001 | 2026-08-02 | OTP: HMAC-SHA256 con pepper obligatorio versionado (`CASHANDO_OTP_PEPPER` + `CASHANDO_OTP_PEPPER_VERSION`); contexto `access_code_id`+`purpose`+código | Espacio de 6 dígitos + rotación de pepper; sin scrypt | `packages/cashando/security/otp.py` | Plan Historia 1.1 / 1.1A | `accepted` |
| DEC-AUTH-002 | 2026-08-02 | `access_codes.sent_at` nullable: NULL hasta envío aceptado; `created_at` = solicitud/generación | Distinguir generación vs entrega | Migración `0002` | Plan Historia 1.1 | `accepted` |
| DEC-AUTH-003 | 2026-08-02 | Índice único parcial `uq_access_codes_one_active_per_email_purpose` sobre `(user_email_id, purpose) WHERE status = 'ACTIVE'` | Un solo código activo concurrente por correo/propósito | Migración `0002` | Plan Historia 1.1 | `accepted` |
| DEC-AUTH-004 | 2026-08-02 | Claves Redis de rate-limit sin PII: `auth:rl:email\|ip:<sha256(canónico)>` (digest, no cifrado) | Evitar correo/IP legibles en Redis | `infrastructure/redis_keys.py` | Historia 1.1B | `accepted` |
| DEC-AUTH-005 | 2026-08-02 | Ventana fija 1 h atómica vía script Lua (`INCR` + `EXPIRE` solo en primera clave) | Evitar claves sin TTL bajo concurrencia | `infrastructure/rate_limit.py` | Historia 1.1B | `accepted` |
| DEC-AUTH-006 | 2026-08-02 | Fallback de rate-limit a conteo `LoginAttempt` en PostgreSQL si Redis falla | No desactivar control de abuso | `rate_limit.py` | Historia 1.1B | `accepted` |
| DEC-AUTH-007 | 2026-08-02 | Cooldown LOGIN usa `AccessCode.created_at` (cualquier status cuenta); no `sent_at` | Alineado a semántica solicitud vs envío | `auth/cooldown.py` | Historia 1.1B | `accepted` |
| DEC-AUTH-008 | 2026-08-02 | Mapeo interno→`LoginAttemptResult` sin alterar enums: p.ej. desconocido/`cooldown`→`CODE_REQUESTED`+`failure_reason`; RL→`RATE_LIMITED`; paused→`ACCOUNT_PAUSED` | Modelo existente insuficiente para todos los matices | `auth/login_attempts.py` | Historia 1.1B | `accepted` |
| DEC-AUTH-009 | 2026-08-02 | `LoginAttempt` de solicitud ALLOWED lo registra **1.1B**; 1.1C no inserta un segundo intento al persistir el código | Evitar doble conteo en fallback PG de rate-limit | `persist_access_code_request.py` | Historia 1.1C | `accepted` |
| DEC-AUTH-010 | 2026-08-02 | Invalidación de códigos ACTIVE previos: `status=INVALIDATED` + `invalidated_at`; sin columna de motivo en el modelo | No inventar migración para reason | `AccessCode` | Historia 1.1C | `accepted` |
| DEC-AUTH-011 | 2026-08-02 | Serializar solicitudes por `SELECT UserEmail … FOR UPDATE` antes de invalidar/insertar; índice parcial como red de seguridad | Concurrencia sin lock Redis de dominio | `persist_access_code_request.py` | Historia 1.1C | `accepted` |
| DEC-AUTH-012 | 2026-08-02 | Compensación PG↔Redis: flush→`SET NX` OTP→commit; fallo Redis⇒rollback; fallo commit⇒`DEL` best-effort | Evitar OTP huérfano o filas sin OTP | `otp_ephemeral_store.py` | Historia 1.1C | `accepted` |
| DEC-AUTH-013 | 2026-08-02 | Outbox `notification.send` con `payload_safe` solo IDs (`notification_id`, `access_code_id`); sin publicar Celery en 1.1C | Minimización; outbox transaccional | `persist_access_code_request.py` | Historia 1.1C | `accepted` |
| DEC-AUTH-014 | 2026-08-02 | Validación de correo con `EmailStr` → HTTP **422** estándar de FastAPI/Pydantic (no forzar 400) | Consistencia con el framework | `schemas/auth.py` | Historia 1.1D | `accepted` |
| DEC-AUTH-015 | 2026-08-02 | IP cliente desde `request.client.host` únicamente; sin confiar en `X-Forwarded-For`/`Forwarded` hasta configurar proxies confiables en producción | Evitar spoofing | `client_ip.py` | Historia 1.1D | `accepted` |
| DEC-AUTH-016 | 2026-08-02 | Mapeo HTTP: silenciosos→202 idéntico; `IP_RATE_LIMITED`→429+`Retry-After`; infra→503 genérico; IP inválida/ausente→503 | Anti-enumeración + abuso | `routers/auth.py` | Historia 1.1D | `accepted` |
| DEC-AUTH-017 | 2026-08-02 | Commit de `LoginAttempt` de 1.1B en caminos no-ALLOWED; en ALLOWED el commit lo hace 1.1C (sin commit extra del endpoint) | Persistencia de abuso sin doble commit | `routers/auth.py` | Historia 1.1D | `accepted` |
| DEC-AUTH-018 | 2026-08-02 | Reclamo Outbox con `FOR UPDATE SKIP LOCKED`; PENDING/FAILED_RETRYABLE → PUBLISHING → Celery → PUBLISHED; fallo broker → FAILED_RETRYABLE | Concurrencia sin Redis como SoT | `outbox/dispatcher.py` | Historia 1.1E | `accepted` |
| DEC-AUTH-019 | 2026-08-02 | Tarea Celery `send_notification(outbox_event_id)` solo con ID; consumidor idempotente ante republicación | Duplicación broker inevitable | `tasks.py` | Historia 1.1E | `accepted` |
| DEC-AUTH-020 | 2026-08-02 | Adaptador `development` escribe buzón local gitignored; bloqueado fuera de development/test; sin SMTP real | Entrega segura en MVP | `notifications/dev_mailbox.py` | Historia 1.1E | `accepted` |
| DEC-AUTH-021 | 2026-08-02 | Tras ACCEPTED: commit PG (`sent_at`, Attempt, Notification) y luego `DEL` OTP Redis best-effort | OTP no vuelve a PostgreSQL | `process_access_code.py` | Historia 1.1E | `accepted` |
| DEC-AUTH-022 | 2026-08-02 | Fallo temporal: OTP permanece + reintento Celery; permanente: invalida AccessCode y borra OTP | Enums existentes sin migración | `process_access_code.py` | Historia 1.1E | `accepted` |

## Notas

- Cualquier desviación funcional debe versionarse en la especificación funcional antes de implementarse.
- Las filas `pending` deben resolverse en un sprint posterior sin improvisar comportamiento.
- Valor persistido de estado activo en `access_codes.status`: texto `'ACTIVE'` (`native_enum=False`).
