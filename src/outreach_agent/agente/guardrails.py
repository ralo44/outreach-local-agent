from dataclasses import dataclass
import re
from typing import Optional
from outreach_agent.db.models import Prospecto

PLACEHOLDER_REGEX = re.compile(r"\[[^\]]{1,50}\]|\{\{[^}]+\}\}")
URL_REGEX = re.compile(r"(?:https?://|www\.)[^\s,;)\]]+", re.IGNORECASE)

MAX_WHATSAPP_CHARS = 800
MAX_EMAIL_SUBJECT_CHARS = 140
MAX_EMAIL_BODY_CHARS = 2000


@dataclass
class ResultadoGuardrail:
    valido: bool
    canal: Optional[str]
    asunto: Optional[str]
    mensaje: str
    motivos: list[str]


def _resolver_canal(canal_sugerido: Optional[str], p: Prospecto) -> tuple[Optional[str], list[str]]:
    motivos: list[str] = []
    tiene_tel = bool(p.telefono and p.telefono.strip())
    tiene_email = bool(p.email and p.email.strip())

    if not tiene_tel and not tiene_email:
        return None, ["sin teléfono ni correo válido"]

    canal = (canal_sugerido or "").strip().lower()
    if canal not in {"whatsapp", "email"}:
        canal = "whatsapp" if tiene_tel else "email"
        motivos.append(f"canal normalizado a '{canal}'")

    if canal == "whatsapp" and not tiene_tel:
        canal = "email"
        motivos.append("sin teléfono; cambiado a 'email'")
    elif canal == "email" and not tiene_email:
        canal = "whatsapp"
        motivos.append("sin correo; cambiado a 'whatsapp'")

    return canal, motivos


def validar_y_ajustar_propuesta(
    prospecto: Prospecto,
    canal_sugerido: Optional[str],
    asunto: Optional[str],
    mensaje: str,
) -> ResultadoGuardrail:
    motivos: list[str] = []
    cuerpo = " ".join((mensaje or "").split()).strip()
    asunto_limpio = " ".join((asunto or "").split()).strip() or None

    canal, motivos_canal = _resolver_canal(canal_sugerido, prospecto)
    motivos.extend(motivos_canal)

    if not canal:
        return ResultadoGuardrail(
            valido=False,
            canal=None,
            asunto=None,
            mensaje=cuerpo,
            motivos=motivos,
        )

    # 1. Regla de asunto según canal
    if canal == "whatsapp":
        if asunto_limpio is not None:
            motivos.append("asunto eliminado por ser canal WhatsApp")
        asunto_limpio = None
    else:
        if not asunto_limpio:
            motivos.append("email sin asunto")
        elif len(asunto_limpio) > MAX_EMAIL_SUBJECT_CHARS:
            asunto_limpio = asunto_limpio[:MAX_EMAIL_SUBJECT_CHARS].rstrip()
            motivos.append("asunto recortado por longitud")

    # 2. Mensaje vacío o longitud
    if not cuerpo:
        motivos.append("mensaje vacío")
    elif canal == "whatsapp" and len(cuerpo) > MAX_WHATSAPP_CHARS:
        motivos.append(f"mensaje de WhatsApp excede {MAX_WHATSAPP_CHARS} caracteres")
    elif canal == "email" and len(cuerpo) > MAX_EMAIL_BODY_CHARS:
        motivos.append(f"mensaje de email excede {MAX_EMAIL_BODY_CHARS} caracteres")

    # 3. Placeholders sin resolver
    texto_completo = f"{asunto_limpio or ''} {cuerpo}".strip()
    if PLACEHOLDER_REGEX.search(texto_completo):
        motivos.append("contiene placeholders sin rellenar")

    # 4. URLs no confirmadas
    sitio_real = (prospecto.sitio_web or "").strip().lower()
    for url in URL_REGEX.findall(texto_completo):
        limpia = url.rstrip(".,;:!?").lower()
        if not sitio_real or (limpia not in sitio_real and sitio_real not in limpia):
            motivos.append(f"URL no confirmada: {limpia}")

    # Consideramos bloqueado si hay placeholders, URLs inventadas, mensaje vacío o canal inválido
    bloqueado = any(
        m.startswith(("mensaje vacío", "contiene placeholders", "URL no confirmada", "email sin asunto", "mensaje de "))
        or m in {"sin teléfono ni correo válido"}
        for m in motivos
    )

    return ResultadoGuardrail(
        valido=not bloqueado,
        canal=canal,
        asunto=asunto_limpio,
        mensaje=cuerpo,
        motivos=motivos,
    )