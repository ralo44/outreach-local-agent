from outreach_agent.canales.base import CanalSender, ResultadoEnvio
from outreach_agent.db.models import Prospecto


class WhatsAppSender(CanalSender):
    def __init__(self, dry_run: bool = True):
        self.dry_run = dry_run

    def enviar(self, prospecto: Prospecto, asunto: str, mensaje: str) -> ResultadoEnvio:
        if not prospecto.telefono:
            return ResultadoEnvio(ok=False, detalle="Prospecto sin teléfono")
        if self.dry_run:
            return ResultadoEnvio(
                ok=True,
                detalle=f"[DRY_RUN WHATSAPP] Para={prospecto.telefono} | Mensaje={mensaje[:60]}...",
            )
        return ResultadoEnvio(
            ok=False,
            detalle="Conector WhatsApp Cloud API pendiente de configurar para envío real",
        )
