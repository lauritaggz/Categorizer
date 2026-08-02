# Flujo de desarrollo — CashAndo

Cada prompt o unidad de trabajo futuro debe abordar **una sola historia** o **un módulo pequeño**.

```text
PLANIFICAR
    ↓
IMPLEMENTAR
    ↓
PROBAR
    ↓
REVISAR
    ↓
DOCUMENTAR
    ↓
CERRAR
```

## Detalle de cada etapa

### 1. PLANIFICAR

- Leer el alcance en los documentos maestros y en `ROADMAP.md` / `MODULE_STATUS.md`.
- Acotar la historia: entradas, salidas, invariantes y fuera de alcance.
- Identificar migraciones, pruebas y riesgos de aislamiento entre usuarios.
- Si hay ambigüedad entre funcional y técnico, registrar pendiente en `DECISION_LOG.md` antes de improvisar.

### 2. IMPLEMENTAR

- Cambiar solo lo necesario para la historia.
- Respetar límites de servicio (`SERVICE_BOUNDARIES.md`) y dependencias de capas (`PROJECT_STRUCTURE.md`).
- No introducir IA, ni persistencia permanente de PDF, ni secretos en el código.

### 3. PROBAR

- Añadir o actualizar pruebas en `tests/` o `services/*/tests/`.
- Usar fixtures sintéticas en `tests/fixtures/` (nunca `real-statements/` ni datos reales).

### 4. REVISAR

- Comprobar DoD (`DEFINITION_OF_DONE.md`).
- Verificar que no se hayan relajado reglas de negocio para “hacer pasar” el código existente.

### 5. DOCUMENTAR

- Actualizar `MODULE_STATUS.md` y, si aplica, arquitectura o decisiones.
- No copiar especificaciones a `apps/frontend/public/`.

### 6. CERRAR

- Integrar solo tras revisión.
- No abrir la siguiente historia en el mismo cambio.

## Precedencia ante conflictos

1. Especificación funcional  
2. Especificación técnica  
3. Código existente (puede estar incompleto)
