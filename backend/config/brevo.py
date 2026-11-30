"""Entrega de e-mails transacionais por HTTPS no Render Free."""

import json
from email.utils import parseaddr
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend


class BrevoEmailBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        sent = 0
        for message in email_messages or ():
            if not message.to:
                continue
            name, sender = parseaddr(message.from_email)
            payload = {
                "sender": {"name": name or "Iron Book", "email": sender},
                "to": [{"email": recipient} for recipient in message.to],
                "subject": message.subject,
                "textContent": message.body,
            }
            request = Request(
                "https://api.brevo.com/v3/smtp/email",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "api-key": settings.BREVO_API_KEY},
                method="POST",
            )
            try:
                with urlopen(request, timeout=settings.EMAIL_TIMEOUT) as response:
                    if response.status != 201:
                        raise OSError
            except OSError:
                if not self.fail_silently:
                    raise OSError("Não foi possível enviar e-mail pelo serviço transacional.") from None
            else:
                sent += 1
        return sent
