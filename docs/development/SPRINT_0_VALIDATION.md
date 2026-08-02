# Validación técnica — Sprint 0

## 1. Fecha y entorno

| Campo | Valor |
| --- | --- |
| Fecha | 2026-08-02 |
| Host | Linux 6.17.0-35-generic |
| Proyecto | `/home/laura/Escritorio/Proyectos/CashAndo` |
| Compose project | `cashando` |
| Objetivo | Validar infraestructura local del starter; **sin** Sprint 1 ni funciones de producto |

## 2. Herramientas detectadas

| Herramienta | Versión |
| --- | --- |
| git | 2.43.0 |
| Docker | 29.7.1 |
| Docker Compose | v5.3.1 |

Se inicializó un repositorio Git vacío en esta validación solo para comprobar exclusiones (`.env`, ZIP). No se realizó commit.

## 3. Auditoría previa (Fase 1)

| Comprobación | Resultado |
| --- | --- |
| PDF maestros en `docs/source-of-truth/` | Presentes (funcional v0.3, técnica v0.1) |
| PDF internos en `apps/frontend/public/` | Ninguno |
| ZIP referenciado por Compose/Makefile/Dockerfiles | No |
| Cambios accidentales en `packages/cashando/**` | No (modelos intactos) |
| Cambios en `migrations/**` | No |
| Lógica de producto en api / email_ingestion | No |
| Worker | Solo ajustes de infraestructura (`health.ping` + rutas de cola Beat) |

## 4. Comandos ejecutados y resultados reales

```text
docker compose -f compose.yaml -f compose.dev.yaml config          → OK
docker compose -f compose.yaml -f compose.dev.yaml build           → OK (api, email-ingestion, worker, scheduler, frontend)
docker compose -f compose.yaml -f compose.dev.yaml up -d           → OK tras corrección PG18
docker compose -f compose.yaml -f compose.dev.yaml run --rm api alembic upgrade head  → 0001_initial_schema
docker compose -f compose.yaml -f compose.dev.yaml run --rm api alembic upgrade head  → idempotente OK
docker compose -f compose.yaml -f compose.dev.yaml run --rm api alembic current       → 0001_initial_schema (head)
curl http://localhost:8000/api/v1/health                           → 200 {"status":"ok","service":"api",...}
curl http://localhost:8001/api/v1/health                           → 200 {"status":"ok","service":"email-ingestion",...}
curl http://localhost:5173/                                        → 200
celery call health.ping                                            → succeeded {'status': 'pong'}
pytest -q (en contenedor api)                                      → 3 passed
ruff check services tests infra                                    → All checks passed
python -m compileall packages services tests infra/scripts         → OK
npm run build (contenedor frontend)                                → OK (tsc -b && vite build)
docker compose ... down && up -d                                   → reinicio reproducible OK
```

## 5. Servicios levantados

| Servicio | Estado verificado |
| --- | --- |
| frontend | Up, HTTP 200 en `:5173` |
| api | Up, Uvicorn, health 200, conexión PG y Redis |
| email-ingestion | Up, health 200 (stub técnico; sin proveedor real) |
| worker | Up, conectado a Redis, colas registradas, `health.ping` OK |
| scheduler | Up, Celery Beat sobre `services.worker.app.celery_app` |
| postgres | Healthy (`pg_isready`) |
| redis | Healthy (`PONG`) |

## 6. Migraciones

- Revisión aplicada: `0001_initial_schema`
- Tablas en `public`: **71** (incluye `alembic_version`)
- Segunda ejecución de `upgrade head`: sin error
- No se crearon migraciones nuevas ni se alteró el diseño de entidades

## 7. Pruebas ejecutadas

| Prueba | Resultado |
| --- | --- |
| Pytest (`tests/integration`) | 3 passed (1 warning Starlette/`httpx` → `httpx2` deprecado) |
| Metadata SQLAlchemy | Cubierta por `test_metadata.py` (parte de los 3) |
| Health API | Cubierta por `test_api.py` + curl real |
| `compileall` Python | OK |
| Ruff (`services`, `tests`, `infra`) | OK (modelos/migraciones excluidos por deuda del starter) |
| Frontend `npm run build` | OK |

## 8. Correcciones realizadas

| ID | Corrección | Motivo |
| --- | --- | --- |
| FIX-01 | Volume PostgreSQL: `/var/lib/postgresql/data` → `/var/lib/postgresql` | PG 18+ exige ese mount |
| FIX-02 | `.gitignore`: `CashAndo_Starter_Tecnico_v0.1.zip` | ZIP no es código activo |
| FIX-03 | `LICENSE` neutral (sin afirmar permisos OSS) | Licencia formal pendiente |
| FIX-04 | Makefile usa `compose.yaml` + `compose.dev.yaml` y ejecuta vía contenedores | Comandos reales y reproducibles |
| FIX-05 | Tarea `health.ping` + rutas Beat → cola `maintenance` | Worker no escuchaba cola default; ping técnico |
| FIX-06 | `httpx` en extras `dev` de `pyproject.toml` | `TestClient` de Starlette lo requiere |
| FIX-07 | Ruff: excluir `packages/cashando` y `migrations`; lint acotado | No reescribir modelos en Sprint 0 |
| FIX-08 | `git init` local + `.env` ignorado | Verificar secretos no rastreados |
| FIX-09 | Ajuste menor de imports en `infra/scripts/export_schema.py` | Lint de infra |

## 9. Advertencias

1. Celery worker/scheduler corren como root en el contenedor (aviso de seguridad del starter; no endurecido aquí).
2. Starlette emite deprecación: preferir `httpx2` en el futuro; con `httpx` las pruebas pasan.
3. Deuda de estilo Ruff en modelos/migraciones del bootstrap: diferida a propósito.
4. Redis sin autenticación en desarrollo local (esperado; no exponer a red pública).
5. El ZIP del starter permanece en disco pero ignorado por Git; no eliminado.

## 10. Bloqueos

Ninguno que impida marcar el Sprint 0 de infraestructura como `VERIFIED`.

Pendientes explícitos (no bloquean el entorno local):

- DEC-ORG-002: partición de `packages/cashando`
- DEC-ORG-005: licencia formal
- Especialización futura de `services/scheduler` (hoy reutiliza `worker.celery_app` a propósito)

## 11. Evidencias reproducibles

```bash
# Config
docker compose -f compose.yaml -f compose.dev.yaml config --quiet

# Estado
docker compose -f compose.yaml -f compose.dev.yaml ps

# Salud
curl -s http://localhost:8000/api/v1/health
curl -s http://localhost:8001/api/v1/health
curl -s -o /dev/null -w '%{http_code}\n' http://localhost:5173/

# Migración
docker compose -f compose.yaml -f compose.dev.yaml run --rm api alembic current

# Worker
docker compose -f compose.yaml -f compose.dev.yaml exec worker \
  celery -A services.worker.app.celery_app:celery_app call health.ping
```

## 12. Comandos para levantar y detener

```bash
cp .env.example .env   # solo la primera vez; valores de desarrollo
make up                # docker compose -f compose.yaml -f compose.dev.yaml up --build -d
make migrate           # alembic upgrade head dentro del servicio api
make down              # detiene el stack (conserva volúmenes de desarrollo)
```

Equivalente explícito:

```bash
docker compose -f compose.yaml -f compose.dev.yaml up --build -d
docker compose -f compose.yaml -f compose.dev.yaml down
```

## Veredicto

**Sprint 0 (infraestructura y entorno local): `VERIFIED`**

Cumple los criterios de Compose válido, imágenes construidas, PG/Redis saludables, migración aplicada, API/frontend/worker/scheduler/email-ingestion operativos en su estado técnico, pruebas existentes en verde, reinicio reproducible y secretos no rastreados. Sin avance a Sprint 1.
