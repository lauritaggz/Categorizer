# Roadmap de CashAndo

Etapas de implementación ordenadas. Sin fechas ni porcentajes de avance: el estado detallado vive en `MODULE_STATUS.md`.

Precedencia: especificación funcional → especificación técnica → código.

CashAndo no utiliza inteligencia artificial en ninguna función del producto.

---

## 1. Sprint 0 — infraestructura y gobierno

Organización del monorepo, documentación de gobierno, exclusiones de secretos, Compose y esqueleto de servicios. Sin lógica de producto nueva.

## 2. Sprint 1 — identidad y autenticación

Usuario, correos principal/recuperación, acceso sin contraseña (OTP), sesiones por dispositivo y acciones sensibles con verificación reciente.

## 3. Sprint 2 — bancos y cuentas

Cuentas de débito, identificadores enmascarados, claves de PDF cifradas por cuenta y reglas de propiedad usuario–cuenta.

## 4. Sprint 3 — recepción de correos

Webhooks del proveedor, idempotencia, mensajes, adjuntos y creación inicial de cartolas.

## 5. Sprint 4 — procesamiento de cartolas

Parsers determinísticos, intentos de procesamiento, validaciones, extracción atómica de movimientos y retención temporal de PDF.

## 6. Sprint 5 — clasificación determinística

Reglas explícitas, separación hecho/clasificación, pendientes, transferencias propias con evidencia y reglas personales autorizadas.

## 7. Sprint 6 — períodos e informes

Períodos mensuales, consolidación, versiones de informe, ventana 28–3, recordatorios y cierre parcial.

## 8. Sprint 7 — facturación y entrega

Cobro por período entregado, bloqueo por pago fallido, publicación web, aceptación de correo y anulación/reembolso si la entrega inicial es imposible.

## 9. Sprint 8 — privacidad y eliminación

Exportaciones y eliminaciones asíncronas, retención, auditoría mínima sin secretos y procesos idempotentes.

## 10. Sprint 9 — endurecimiento y producción

Congelar migración bootstrap, seguridad, monitoreo, proxy, despliegue productivo y endurecimiento operativo.
