import re
from typing import Optional
import httpx
from outreach_agent.db.models import Prospecto

EMAIL_REGEX = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")
IGNORED_EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".css", ".js")


def _extraer_primer_email_valido(html: str) -> Optional[str]:
    for match in EMAIL_REGEX.findall(html):
        correo = match.lower()
        if correo.endswith(IGNORED_EXTENSIONS):
            continue
        if "example.com" in correo or "sentry" in correo:
            continue
        return correo
    return None


def enriquecer_prospecto(prospecto: Prospecto, timeout: float = 8.0) -> Prospecto:
    if not prospecto.sitio_web or prospecto.email:
        return prospecto

    headers = {
        "User-Agent": "OutreachLocalAgentBot/0.1 (+contacto-comercial-b2b)"
    }
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            resp = client.get(prospecto.sitio_web, headers=headers)
            if resp.status_code == 200:
                correo = _extraer_primer_email_valido(resp.text)
                if correo:
                    prospecto.email = correo
    except Exception:
        # Si el sitio tarda o bloquea la consulta, conservamos el prospecto con su teléfono/web
        pass

    return prospecto