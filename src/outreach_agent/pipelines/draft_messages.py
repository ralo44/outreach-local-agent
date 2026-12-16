import time
from outreach_agent.agente.graph_or_runner import build_default_agent
from outreach_agent.agente.guardrails import validar_y_ajustar_propuesta
from outreach_agent.agente.prompts import ACTIVE_PROMPT_VERSION
from outreach_agent.config import settings
from outreach_agent.db.repository import ProspectoRepository
from outreach_agent.prospeccion.enrichment import enriquecer_prospecto  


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
    inicio_total = time.perf_counter()
    for intento in range(1, max_reintentos + 1):
        try:
            resultado = agent.generar_con_metricas(prospecto)
            return resultado, intento
        except Exception as exc:
            if intento == max_reintentos or not _es_error_transitorio(exc):
                latencia_total_ms = int((time.perf_counter() - inicio_total) * 1000)
                raise RuntimeError(
                    f"{exc}|intentos={intento}|latencia_ms={latencia_total_ms}"
                ) from exc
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

        p = enriquecer_prospecto(p)
        tuvo_web = bool(getattr(p, "resumen_web", None))

        try:
            gen, intentos = _generar_con_reintentos(agent, p)
        except Exception as exc:
            partes = str(exc).split("|")
            mensaje_err = partes[0]
            intentos_fallidos = 1
            latencia_fallida = 0
            for parte in partes[1:]:
                if parte.startswith("intentos="):
                    intentos_fallidos = int(parte.split("=", 1)[1])
                elif parte.startswith("latencia_ms="):
                    latencia_fallida = int(parte.split("=", 1)[1])

            repo.registrar_traza(
                prospecto_id=p.id,
                prompt_version=ACTIVE_PROMPT_VERSION,
                model_name=settings.gemini_model,
                latencia_ms=latencia_fallida,
                intentos=intentos_fallidos,
                tuvo_resumen_web=tuvo_web,
                guardrail_valido=False,
                estado="error",
                error_msg=mensaje_err,
            )
            print(
                f"Error definitivo generando borrador para [{p.id}] {p.nombre_negocio}: {mensaje_err}"
            )
            continue

        propuesta = gen.propuesta
        validacion = validar_y_ajustar_propuesta(
            prospecto=p,
            canal_sugerido=propuesta.canal_recomendado,
            asunto=propuesta.asunto,
            mensaje=propuesta.mensaje,
        )

        motivos_str = ", ".join(validacion.motivos) if validacion.motivos else None

        if not validacion.valido or not validacion.canal:
            repo.registrar_traza(
                prospecto_id=p.id,
                prompt_version=gen.prompt_version,
                model_name=gen.model_name,
                canal_recomendado=propuesta.canal_recomendado,
                canal_final=validacion.canal,
                tuvo_resumen_web=tuvo_web,
                intentos=intentos,
                latencia_ms=gen.latencia_ms,
                input_tokens=gen.input_tokens,
                output_tokens=gen.output_tokens,
                guardrail_valido=False,
                guardrail_motivos=motivos_str,
                estado="retenido_guardrail",
            )
            print(
                f"Borrador retenido para revisión [{p.id}] {p.nombre_negocio}: "
                f"{motivos_str or 'no válido'}"
            )
            continue

        repo.guardar_borrador(
            prospecto_id=p.id,
            asunto=validacion.asunto or "",
            cuerpo=validacion.mensaje,
            canal=validacion.canal,
        )
        repo.registrar_traza(
            prospecto_id=p.id,
            prompt_version=gen.prompt_version,
            model_name=gen.model_name,
            canal_recomendado=propuesta.canal_recomendado,
            canal_final=validacion.canal,
            tuvo_resumen_web=tuvo_web,
            intentos=intentos,
            latencia_ms=gen.latencia_ms,
            input_tokens=gen.input_tokens,
            output_tokens=gen.output_tokens,
            guardrail_valido=True,
            guardrail_motivos=motivos_str,
            estado="ok",
        )
        print(f"Borrador listo para [{p.id}] {p.nombre_negocio} vía {validacion.canal}")

        if idx < len(pendientes) - 1 and pausa_entre_items > 0:
            time.sleep(pausa_entre_items)


if __name__ == "__main__":
    run_draft_pipeline()