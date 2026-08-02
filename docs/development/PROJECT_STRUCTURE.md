# Estructura del repositorio CashAndo

Este documento describe la organización del monorepo, qué puede vivir en cada carpeta y las dependencias permitidas entre capas.

La fuente de verdad del producto es:

- `docs/source-of-truth/CashAndo_Especificacion_Funcional_Maestra_v0.3.pdf`
- `docs/source-of-truth/CashAndo_Especificacion_Tecnica_Maestra_v0.1.pdf`

## Vista general

```text
apps/           → aplicaciones de usuario (frontend)
services/       → procesos desplegables (API, ingestión, worker, scheduler)
packages/       → bibliotecas compartidas (sin proceso propio)
migrations/     → Alembic (única vía de cambio de esquema)
tests/          → pruebas transversales (integración, e2e, contrato, fixtures)
docs/           → documentación y fuente de verdad
infra/          → Docker, proxy, scripts, monitoreo
storage/        → almacenamiento temporal local (no permanente)
```

## Responsabilidad por carpeta

### `apps/frontend`

| Puede | No debe |
| --- | --- |
| UI React + TypeScript + Vite | Lógica de negocio financiera |
| Consumo HTTPS REST de la API | Lectura directa de PostgreSQL o Redis |
| Recursos públicos en `public/` (favicon, logos) | Documentos maestros ni especificaciones internas |
| Estado de presentación | Parsers de PDF, cifrado de claves, cobros |

`public/` es exclusivamente para assets servidos al navegador. Los PDF de especificación permanecen en `docs/source-of-truth/`.

### `services/api`

| Puede | No debe |
| --- | --- |
| Autenticación, comandos y consultas de usuario | Procesar PDF de forma síncrona |
| Coordinación de dominio y permisos | Contener parsers o render de informes pesados |
| Publicar trabajos Celery por ID de entidad | Guardar PDF o secretos en Redis |

### `services/email_ingestion`

| Puede | No debe |
| --- | --- |
| Webhooks del proveedor de correo | Autenticación de usuarios finales |
| Registro de mensajes, adjuntos y cartolas iniciales | Clasificación financiera ni consolidación |
| Validación de firma del proveedor | Exponer endpoints de producto al frontend |

### `services/worker`

| Puede | No debe |
| --- | --- |
| Tareas de cartolas, informes, notificaciones, cobros, mantenimiento | Servir HTTP al usuario |
| Usar paquetes compartidos y almacenamiento temporal | Tratar Redis como fuente de verdad |
| Sesiones SQLAlchemy propias por tarea | Compartir AsyncSession entre trabajos concurrentes |

### `services/scheduler`

| Puede | No debe |
| --- | --- |
| Publicar recordatorios, cierres, reintentos, retención | Modificar movimientos ni informes directamente |
| Celery Beat / programación | Sustituir al worker en el procesamiento |

**Estado actual:** el proceso Beat de Compose sigue apuntando a `services.worker.app.celery_app` hasta especializar este servicio. Ver `DECISION_LOG.md` (DEC-ORG-003).

### `packages/`

Bibliotecas importables. No exponen puertos ni procesos.

| Paquete objetivo | Responsabilidad |
| --- | --- |
| `domain` | Tipos, invariantes y reglas de dominio sin I/O |
| `database` | Sesión, Base SQLAlchemy, acceso a datos |
| `parsers` | Parsers determinísticos de cartolas PDF |
| `security` | Cifrado, OTP, firmas; nunca logging de secretos |
| `reports` | Consolidación y render HTML/PDF de informes |
| `notifications` | Plantillas y envío transaccional |
| `common` | Utilidades transversales sin acoplar dominios |

**Estado actual:** el starter concentra modelos, DB y configuración en `packages/cashando`. La partición modular está planificada; no se movió código para no romper imports del esqueleto. Ver DEC-ORG-002.

### `migrations/`

Única vía para cambiar el esquema en ambientes compartidos. No colocar lógica de negocio aquí.

### `tests/`

| Subcarpeta | Uso |
| --- | --- |
| `integration/` | API, metadata y flujos entre componentes |
| `end_to_end/` | Flujos completos (correo → informe) |
| `contract/` | Contratos entre servicios / webhooks |
| `fixtures/` | Datos sintéticos (nunca cartolas reales) |

Las pruebas unitarias de un servicio pueden vivir también en `services/<nombre>/tests/`.

### `docs/`

| Subcarpeta | Uso |
| --- | --- |
| `source-of-truth/` | Especificaciones maestras (PDF oficiales) |
| `development/` | Estructura, roadmap, DoD, flujo, estado de módulos |
| `architecture/` | Visión de sistema, diagramas, límites |
| `decisions/` | Registro de decisiones técnicas |

### `infra/`

Docker compartido, reverse-proxy, scripts operativos y monitoreo. No lógica de producto.

### `storage/temporary/`

PDF y artefactos con vencimiento verificable. No es almacenamiento permanente de cartolas. Contenido ignorado por git salvo `.gitkeep`.

## Dependencias permitidas entre capas

```text
apps/frontend          → solo HTTP hacia services/api
services/*             → packages/* , no entre sí por imports profundos de app
packages/domain        → packages/common (si aplica)
packages/database      → packages/domain , packages/common
packages/parsers       → packages/domain , packages/common
packages/security      → packages/common
packages/reports       → packages/domain , packages/common
packages/notifications → packages/common
packages/common        → sin dependencias internas de otros packages de dominio
migrations             → packages/database (o cashando.db mientras exista el monolito)
tests/*                → services y packages bajo prueba
```

Reglas:

1. El frontend no importa paquetes Python ni accede a Redis/PostgreSQL.
2. Los servicios no comparten bases de datos alternativas: PostgreSQL es la fuente de verdad.
3. Redis es broker/cache temporal; reconstruible desde outbox y entidades pendientes.
4. Los mensajes Celery llevan identificadores de entidad, nunca el PDF ni claves.
5. CashAndo no introduce inteligencia artificial en ninguna capa.

## Qué no debe vivir en el repositorio

- Cartolas PDF reales ni dumps financieros de usuarios.
- Credenciales de banca en línea, PIN, OTP bancarios o claves dinámicas.
- Secretos de producción en `.env` versionado (usar `.env.example` solo con ficticios).
- Copias de la especificación maestra dentro de `apps/frontend/public/`.
