# Definition of Done — CashAndo

Una historia o cambio se considera **terminado** únicamente cuando cumple todos los puntos siguientes.

## Criterios obligatorios

1. **Respeta los documentos maestros**  
   Comportamiento alineado con la especificación funcional; arquitectura y datos con la especificación técnica. Si hay conflicto, prevalece la funcional y se registra la duda en `DECISION_LOG.md`.

2. **Alcance acotado**  
   Una sola historia o un módulo pequeño por cambio integrado. Sin “viajes” de alcance.

3. **Validaciones**  
   Entradas, estados e invariantes validados en el borde correspondiente (API, worker, parser, etc.).

4. **Pruebas**  
   Pruebas automatizadas proporcionales al riesgo (unitarias, integración, contrato o e2e según el caso). Fixtures sintéticas; nunca cartolas ni datos reales de usuarios.

5. **Sin secretos**  
   No se versionan `.env`, claves, PEM ni credenciales. `.env.example` solo con valores ficticios.

6. **Aislamiento entre usuarios**  
   Toda consulta o comando garantiza propiedad/autorización del usuario dueño de los datos.

7. **Migración cuando modifica datos**  
   Cambios de esquema solo vía Alembic en `migrations/`. No alterar producción a mano.

8. **Documentación actualizada**  
   Si cambia comportamiento, límites de servicio o estado de módulo: actualizar `MODULE_STATUS.md`, y si aplica arquitectura o decisiones.

9. **Linters y pruebas en verde**  
   Las comprobaciones del repositorio aplicables al cambio deben pasar antes de integrar.

10. **Revisión antes de integrar**  
    El cambio fue revisado (humano o proceso acordado) antes de fusionarse a la rama principal.

## Exclusiones explícitas del producto

- CashAndo **no** utiliza inteligencia artificial.
- Redis **no** es fuente de verdad.
- Los PDF de cartolas **no** se almacenan de forma permanente.

## No es “Done”

- Carpeta creada sin comportamiento.
- Modelo vacío o stub sin pruebas ni criterios de aceptación.
- Documentación que contradice los PDF maestros sin decisión registrada.
