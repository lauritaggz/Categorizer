# Visión general del sistema — CashAndo

CashAndo recibe cartolas bancarias PDF por correo, extrae movimientos con **parsers determinísticos**, clasifica gastos con **reglas explícitas**, consolida varias cuentas y genera un informe mensual HTML y PDF.

**CashAndo no utiliza inteligencia artificial en ninguna función del producto.**

## Componentes

| Componente | Rol |
| --- | --- |
| **Frontend React** | Interfaz TypeScript + Vite. Administra la relación con el servicio (acceso, cuentas, estados, informes, suscripción, privacidad). Consume solo la API por HTTPS REST. |
| **API FastAPI + Uvicorn** | Autenticación, consultas, comandos de usuario, permisos y coordinación de dominio. No procesa PDF de forma síncrona. |
| **PostgreSQL** | Fuente de verdad: estados, datos financieros normalizados, auditoría y outbox. |
| **Redis** | Broker Celery, coordinación temporal y expiraciones. **No** es fuente de verdad financiera; puede reconstruirse desde el outbox. |
| **Celery (worker)** | Cartolas, consolidaciones, informes, notificaciones, cobros y mantenimiento. Mensajes con IDs de entidad, nunca el PDF ni claves. |
| **Scheduler (Celery Beat)** | Recordatorios, cierres, reintentos, retención y detección de tareas atascadas. No modifica movimientos ni informes directamente. |
| **Email ingestion** | Webhooks del proveedor de correo, registro de mensajes/adjuntos y creación inicial de cartolas. |
| **Almacenamiento temporal** | PDF originales y exportaciones con vencimiento verificable. No almacenamiento permanente de cartolas. |
| **Docker Compose** | Orquestación local y base para producción (`compose.yaml`, `compose.dev.yaml`, `compose.production.yaml`). |

## Flujo lógico (alto nivel)

```text
Correo + PDF
    → email-ingestion (metadatos / cartola inicial)
    → outbox / cola Celery
    → worker (parseo, clasificación, consolidación, informe, cobro, notificación)
    → PostgreSQL (estado durable)
    → API ← frontend / enlaces de informe
```

## Consistencia

- Cambios de negocio y evento outbox en la misma transacción.
- Consumidores idempotentes.
- Cada tarea Celery abre su propia sesión SQLAlchemy.
- React habla únicamente con FastAPI.

## Referencias

- `docs/source-of-truth/` — especificaciones maestras
- `docs/architecture/SERVICE_BOUNDARIES.md` — límites por servicio
- `docs/architecture/architecture.png` — diagrama del starter
- `docs/architecture/domain_erd.png` — ERD inicial
