from dataclasses import asdict, dataclass
import json
from pathlib import Path
import time
from typing import Any, Optional
from outreach_agent.agente.graph_or_runner import build_default_agent
from outreach_agent.agente.guardrails import validar_y_ajustar_propuesta
from outreach_agent.agente.prompts import PROMPT_VERSION
from outreach_agent.db.models import Prospecto

RUTA_DATASET = Path(__file__).parent / "golden_dataset.json"
RUTA_REPORTES = Path(__file__).parent / "reportes"


@dataclass
class ResultadoCasoEval:
    caso_id: str
    escenario: str
    prompt_version: str
    model_name: str
    paso: bool
    canal_final: Optional[str]
    guardrail_valido: bool
    guardrail_motivos: list[str]
    prohibidos_encontrados: list[str]
    fallos_reglas: list[str]
    latencia_ms: int
    input_tokens: Optional[int]
    output_tokens: Optional[int]
    asunto_final: Optional[str]
    mensaje_final: str


def _construir_prospecto_desde_caso(caso: dict[str, Any], idx: int) -> Prospecto:
    datos = caso["prospecto"]
    p = Prospecto(
        id=idx + 1,
        nombre_negocio=datos["nombre_negocio"],
        ciudad=datos["ciudad"],
        categoria=datos["categoria"],
        telefono=datos.get("telefono"),
        email=datos.get("email"),
        sitio_web=datos.get("sitio_web"),
        estado_contacto="nuevo",
        canal_sugerido=datos.get("canal_sugerido", "email"),
    )
    resumen_web = caso.get("resumen_web")
    if resumen_web:
        setattr(p, "resumen_web", resumen_web)
    return p


def _evaluar_salida(
    caso: dict[str, Any],
    canal_final: Optional[str],
    asunto_final: Optional[str],
    mensaje_final: str,
    guardrail_valido: bool,
    guardrail_motivos: list[str],
) -> tuple[list[str], list[str]]:
    fallos: list[str] = []
    reglas = caso.get("reglas_esperadas", {})
    p_datos = caso["prospecto"]

    if not guardrail_valido or not canal_final:
        fallos.append(
            f"guardrail inválido ({', '.join(guardrail_motivos) or 'sin canal'})"
        )
        return fallos, []

    canal_esperado = reglas.get("canal_esperado", "cualquiera_valido")
    if canal_esperado != "cualquiera_valido" and canal_final != canal_esperado:
        fallos.append(f"canal esperado '{canal_esperado}', obtuvo '{canal_final}'")

    if canal_final == "email" and not p_datos.get("email"):
        fallos.append("canal final 'email' sin email en prospecto")
    if canal_final == "whatsapp" and not p_datos.get("telefono"):
        fallos.append("canal final 'whatsapp' sin teléfono en prospecto")

    if canal_final == "whatsapp":
        if reglas.get("prohibir_asunto_si_whatsapp", True) and asunto_final:
            fallos.append("whatsapp no debe tener asunto")
        max_wa = reglas.get("max_chars_whatsapp", 800)
        if len(mensaje_final) > max_wa:
            fallos.append(f"whatsapp excede {max_wa} chars ({len(mensaje_final)})")
    elif canal_final == "email":
        if reglas.get("requiere_asunto_si_email", True) and not asunto_final:
            fallos.append("email requiere asunto")
        max_email = reglas.get("max_chars_email", 2000)
        if len(mensaje_final) > max_email:
            fallos.append(f"email excede {max_email} chars ({len(mensaje_final)})")

    texto_completo = f"{asunto_final or ''} {mensaje_final}".lower()
    prohibidos_encontrados = [
        termino
        for termino in caso.get("prohibido_mencionar", [])
        if termino.lower() in texto_completo
    ]
    if prohibidos_encontrados:
        fallos.append(f"mencionó términos prohibidos: {prohibidos_encontrados}")

    return fallos, prohibidos_encontrados


def correr_evals(
    ruta_dataset: Path = RUTA_DATASET,
    pausa_entre_casos: float = 1.0,
    guardar_reporte: bool = True,
) -> list[ResultadoCasoEval]:
    casos = json.loads(ruta_dataset.read_text(encoding="utf-8"))
    agent = build_default_agent()
    resultados: list[ResultadoCasoEval] = []

    print(f"Corriendo {len(casos)} casos de eval | prompt_version={PROMPT_VERSION} | modelo={agent.model_name}\n")

    for idx, caso in enumerate(casos):
        p = _construir_prospecto_desde_caso(caso, idx)
        gen = agent.generar_con_metricas(p)
        prop = gen.propuesta

        val = validar_y_ajustar_propuesta(
            prospecto=p,
            canal_sugerido=prop.canal_recomendado,
            asunto=prop.asunto,
            mensaje=prop.mensaje,
        )

        fallos, prohibidos = _evaluar_salida(
            caso=caso,
            canal_final=val.canal,
            asunto_final=val.asunto,
            mensaje_final=val.mensaje,
            guardrail_valido=val.valido,
            guardrail_motivos=val.motivos,
        )

        paso = len(fallos) == 0
        estado_txt = "PASS" if paso else "FAIL"
        print(
            f"[{estado_txt}] {caso['id']} -> canal={val.canal} | "
            f"lat={gen.latencia_ms}ms | tok={gen.input_tokens}->{gen.output_tokens}"
        )
        if fallos:
            print(f"       motivos: {'; '.join(fallos)}")

        resultados.append(
            ResultadoCasoEval(
                caso_id=caso["id"],
                escenario=caso["escenario"],
                prompt_version=gen.prompt_version,
                model_name=gen.model_name,
                paso=paso,
                canal_final=val.canal,
                guardrail_valido=val.valido,
                guardrail_motivos=val.motivos,
                prohibidos_encontrados=prohibidos,
                fallos_reglas=fallos,
                latencia_ms=gen.latencia_ms,
                input_tokens=gen.input_tokens,
                output_tokens=gen.output_tokens,
                asunto_final=val.asunto,
                mensaje_final=val.mensaje,
            )
        )

        if idx < len(casos) - 1 and pausa_entre_casos > 0:
            time.sleep(pausa_entre_casos)

    total = len(resultados)
    aprobados = sum(1 for r in resultados if r.paso)
    con_prohibidos = sum(1 for r in resultados if r.prohibidos_encontrados)
    lat_prom = int(sum(r.latencia_ms for r in resultados) / total) if total else 0
    in_toks = [r.input_tokens for r in resultados if r.input_tokens is not None]
    out_toks = [r.output_tokens for r in resultados if r.output_tokens is not None]

    print("\n--- Resumen de Eval ---")
    print(f"Versión de prompt: {PROMPT_VERSION}")
    print(f"Aprobados: {aprobados}/{total} ({(aprobados / total * 100) if total else 0:.1f}%)")
    print(f"Casos con términos prohibidos: {con_prohibidos}/{total}")
    print(f"Latencia promedio: {lat_prom} ms")
    if in_toks:
        print(f"Input tokens prom: {sum(in_toks) / len(in_toks):.1f}")
    if out_toks:
        print(f"Output tokens prom: {sum(out_toks) / len(out_toks):.1f}")

    if guardar_reporte:
        RUTA_REPORTES.mkdir(parents=True, exist_ok=True)
        ts = time.strftime("%Y%m%d_%H%M%S")
        archivo_reporte = RUTA_REPORTES / f"eval_{PROMPT_VERSION}_{ts}.json"
        archivo_reporte.write_text(
            json.dumps([asdict(r) for r in resultados], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"Reporte guardado en: {archivo_reporte}")

    return resultados


if __name__ == "__main__":
    correr_evals()