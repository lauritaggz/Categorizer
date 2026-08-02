# services/scheduler

Proceso de programación (Celery Beat). Publica tareas periódicas; **no** modifica movimientos ni informes directamente.

## Decisión vigente (DEC-ORG-003 · accepted)

El servicio Compose `scheduler` ejecuta Beat contra la aplicación Celery del worker:

```text
celery -A services.worker.app.celery_app:celery_app beat
```

Es coherente con el starter: un solo `celery_app`, dos procesos (worker y beat). **No** se duplica la aplicación Celery solo para separar carpetas.

## Estado

- Dockerfile y carpeta presentes para el monorepo.
- Validado en Sprint 0: proceso Beat estable, broker Redis, sin reinicios.
- No se programaron recordatorios mensuales de producto en esta fase.
