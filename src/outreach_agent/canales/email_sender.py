from outreach_agent.canales.base import CanalSender, ResultadoEnvio
from outreach_agent.db.models import Prospecto


class EmailSender(CanalSender):
    def __init__(self, dry_run: bool = True):
        self.dry_run = dry_run

    def enviar(self, prospecto: Prospecto, asunto: str, mensaje: str) -> ResultadoEnvio:
        if not prospecto.email:
            return ResultadoEnvio(ok=False, detalle="Prospecto sin correo electrónico")
        if self.dry_run:
            return ResultadoEnvio(
                ok=True,
                detalle=f"[DRY_RUN EMAIL] Para={prospecto.email} | Asunto={asunto}",
            )
        return ResultadoEnvio(
            ok=False,
            detalle="Conector SMTP/API de correo pendiente de configurar para envío real",
        )
