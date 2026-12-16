import random
import time
from outreach_agent.canales.email_sender import EmailSender
from outreach_agent.canales.whatsapp_sender import WhatsAppSender
from outreach_agent.config import settings
from outreach_agent.db.repository import ProspectoRepository


def run_send_pipeline(pausa_min: float = 1.0, pausa_max: float = 3.0) -> None:
    repo = ProspectoRepository(settings.database_url)
    enviados_hoy = repo.contar_enviados_hoy()
    restantes = max(0, settings.daily_send_limit - enviados_hoy)
    if restantes == 0:
        print("Se alcanzó el límite diario de envíos.")
        return

    aprobados = repo.listar_por_estado("aprobado", limite=restantes)
    email_sender = EmailSender(dry_run=settings.dry_run)
    wa_sender = WhatsAppSender(dry_run=settings.dry_run)

    for p in aprobados:
        if p.estado_contacto == "opt_out":
            continue
        if not p.mensaje_borrador:
            continue

        sender = wa_sender if p.canal_sugerido == "whatsapp" else email_sender
        resultado = sender.enviar(
            prospecto=p,
            asunto=p.asunto_borrador or "Atención a clientes por WhatsApp y llamadas",
            mensaje=p.mensaje_borrador,
        )

        if resultado.ok:
            repo.marcar_contactado(p.id, p.canal_sugerido, resultado.detalle)
            print(f"OK [{p.id}] {p.nombre_negocio}: {resultado.detalle}")
        else:
            repo.registrar_error(p.id, p.canal_sugerido, resultado.detalle)
            print(f"ERROR [{p.id}] {p.nombre_negocio}: {resultado.detalle}")

        time.sleep(random.uniform(pausa_min, pausa_max))


if __name__ == "__main__":
    run_send_pipeline()
