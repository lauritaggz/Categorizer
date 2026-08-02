# Límites de servicios — CashAndo

Definición de responsabilidades y fronteras. Detalle de escrituras permitidas: Especificación Técnica Maestra v0.1 §8.

## frontend

- **Hace:** UI React; formularios; navegación; llamadas REST a la API.
- **No hace:** SQL, Redis, parsers, cifrado de claves de PDF, webhooks de correo o pagos.
- **Depende de:** `services/api` únicamente (HTTPS).

## api

- **Hace:** identidad/acceso, cuentas, decisiones de usuario, reglas autorizadas, suscripción, solicitudes de privacidad, consultas de estado, encolado de trabajos por ID.
- **No hace:** parseo síncrono de PDF; render pesado de informes; aceptar webhooks del proveedor de correo.
- **Escribe (cuando exista la lógica):** usuarios, correos, sesiones, cuentas, decisiones, reglas autorizadas, suscripción, privacidad.

## email-ingestion

- **Hace:** validar webhooks, registrar correo/adjunto, crear cartola inicial, responder flujos de correo ligados a informes según diseño.
- **No hace:** autenticación de sesión web; clasificación; consolidación; cobros.
- **Escribe:** correos entrantes, adjuntos, metadatos de proveedor, creación inicial de cartolas.

## worker

- **Hace:** procesamiento de cartolas, consolidaciones, informes, notificaciones, cobros, retención/mantenimiento.
- **No hace:** servir HTTP de producto; programar Beat (eso es scheduler).
- **Escribe:** según cola (intentos, movimientos, clasificación, consolidaciones, informes, intentos de cobro, envíos, retención).
- **Regla:** una sesión DB por tarea; mensajes sin PDF ni secretos.

## scheduler

- **Hace:** publicar tareas periódicas (outbox, recordatorios, cierres, reintentos, retención, tareas atascadas).
- **No hace:** modificar movimientos ni informes directamente.
- **Estado actual:** proceso Compose ejecuta Beat sobre `services.worker.app.celery_app` (DEC-ORG-003).

## PostgreSQL

- **Hace:** fuente oficial de estados, datos financieros normalizados, auditoría y outbox.
- **No hace:** broker de colas; cache de sesión de aplicación como verdad.

## Redis

- **Hace:** broker Celery, backends de resultado, coordinación temporal, expiraciones.
- **No hace:** fuente de verdad financiera.
- **Prohibido almacenar:** PDF, claves de cartolas, movimientos completos como verdad durable.

## Almacenamiento temporal

- **Hace:** PDF originales y exportaciones con vencimiento verificable (p. ej. procesados ≤ 24 h; errores/pendientes ≤ 7 días según especificación).
- **No hace:** archivo permanente de cartolas ni respaldo a largo plazo de PDF de usuario.
- **Ubicación en repo:** `storage/temporary/` (contenido ignorado por git).

## Resumen de no negociables

1. Redis ≠ fuente de verdad.  
2. PDF ≠ almacenamiento permanente.  
3. Sin inteligencia artificial.  
4. Frontend ≠ acceso directo a datos.
