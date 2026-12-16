import time
from outreach_agent.agente.graph_or_runner import build_default_agent
from outreach_agent.config import settings
from outreach_agent.db.repository import ProspectoRepository


def _es_error_transitorio(exc: Exception) -> bool:
    texto = str(exc).lower()
    return any(
        marcador in texto
        for marcador in (
            "503",
            "unavailable",
            "429",
            "resource_exhausted",
            "rate limit",
            "timeout",
            "timed out",
            "connection",
            "temporarily",
        )
    )


def _generar_con_reintentos(agent, prospecto, max_reintentos: int = 3):
    espera = 2.0
    for intento in range(1, max_reintentos + 1):
        try:
            return agent.generar_propuesta(prospecto)
        except Exception as exc:
            if intento == max_reintentos or not _es_error_transitorio(exc):
                raise
            print(
                f"Aviso: intento {intento}/{max_reintentos} falló para [{prospecto.id}] "
                f"{prospecto.nombre_negocio} ({exc}). Reintentando en {espera:.1f}s..."
            )
            time.sleep(espera)
            espera *= 2


def run_draft_pipeline(limite: int = 20, pausa_entre_items: float = 1.5) -> None:
    repo = ProspectoRepository(settings.database_url)
    agent = build_default_agent()
    pendientes = repo.listar_por_estado("nuevo", limite=limite)

    for idx, p in enumerate(pendientes):
        if not p.email and not p.telefono:
            continue

        try:
            propuesta = _generar_con_reintentos(agent, p)
        except Exception as exc:
            print(
                f"Error definitivo generando borrador para [{p.id}] {p.nombre_negocio}: {exc}"
            )
            continue

        canal = propuesta.canal_recomendado
        if canal == "whatsapp" and not p.telefono and p.email:
            canal = "email"
        elif canal == "email" and not p.email and p.telefono:
            canal = "whatsapp"

        repo.guardar_borrador(
            prospecto_id=p.id,
            asunto=propuesta.asunto,
            cuerpo=propuesta.mensaje,
            canal=canal,
        )
        print(f"Borrador listo para [{p.id}] {p.nombre_negocio} vía {canal}")

        if idx < len(pendientes) - 1 and pausa_entre_items > 0:
            time.sleep(pausa_entre_items)


if __name__ == "__main__":
    run_draft_pipeline()