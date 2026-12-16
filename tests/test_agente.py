from outreach_agent.agente.schemas import PropuestaContacto


def test_schema_propuesta():
    p = PropuestaContacto(
        canal_recomendado="email",
        asunto="Agendar citas sin esperas",
        mensaje="Hola, te comparto una demo para tu clínica.",
        motivo="Atención de citas",
    )
    assert p.canal_recomendado == "email"
