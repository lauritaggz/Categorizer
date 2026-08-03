"""Access-code email template (plain text, development-grade)."""

from __future__ import annotations

from cashando.notifications.sender import PreparedMessage


def compose_access_code_message(
    *,
    to_address: str,
    otp: str,
    expires_in_minutes: int,
    notification_id: str,
    product_name: str = "CashAndo",
) -> PreparedMessage:
    if len(otp) != 6 or not otp.isdigit():
        raise ValueError("otp must be exactly six digits")
    if expires_in_minutes <= 0:
        raise ValueError("expires_in_minutes must be positive")

    subject = f"Tu código de acceso a {product_name}"
    body = (
        f"Código: {otp}\n"
        f"\n"
        f"Este código vence en {expires_in_minutes} minutos.\n"
        f"Si no solicitaste este código, puedes ignorar este mensaje.\n"
    )
    return PreparedMessage(
        to_address=to_address,
        subject=subject,
        body=body,
        notification_id=notification_id,
        product_name=product_name,
    )
