from outreach_agent.canales.email_sender import EmailSender
from outreach_agent.db.models import Prospecto


def test_email_sender_dry_run():
    sender = EmailSender(dry_run=True)
    p = Prospecto(
        id=1,
        nombre_negocio="Prueba",
        ciudad="Mérida",
        categoria="clínica",
        email="prueba@ejemplo.com",
    )
    res = sender.enviar(p, "Asunto", "Cuerpo")
    assert res.ok is True
    assert "DRY_RUN" in res.detalle
