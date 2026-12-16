from dataclasses import dataclass
import time
from typing import Optional
from google import genai
from google.genai import types
from outreach_agent.agente.prompts import PROMPT_VERSION, SYSTEM_PROMPT
from outreach_agent.agente.schemas import PropuestaContacto
from outreach_agent.config import settings
from outreach_agent.db.models import Prospecto


@dataclass
class ResultadoGeneracion:
    propuesta: PropuestaContacto
    prompt_version: str
    model_name: str
    latencia_ms: int
    input_tokens: Optional[int]
    output_tokens: Optional[int]


class OutreachAgent:
    def __init__(self, api_key: str, model_name: str):
        self.client = genai.Client(api_key=api_key)
        self.model_name = model_name

    def _construir_prompt(self, p: Prospecto) -> str:
        resumen_web = getattr(p, "resumen_web", None)
        hechos = [
            f"- Nombre del negocio: {p.nombre_negocio}",
            f"- Categoría: {p.categoria}",
            f"- Ciudad: {p.ciudad}",
        ]
        if p.sitio_web:
            hechos.append(f"- Sitio web confirmado: {p.sitio_web}")
        if p.telefono:
            hechos.append(f"- Teléfono disponible: {p.telefono}")
        if p.email:
            hechos.append(f"- Correo disponible: {p.email}")
        if resumen_web:
            hechos.append(f"- Extracto del sitio web: {resumen_web}")

        faltantes = [
            campo
            for campo, presente in [
                ("sitio web", bool(p.sitio_web)),
                ("teléfono", bool(p.telefono)),
                ("correo electrónico", bool(p.email)),
                ("extracto del sitio web", bool(resumen_web) if p.sitio_web else True),
            ]
            if not presente
        ]

        return f"""
Hechos confirmados del prospecto (usa SOLO esta información como base factual):
{chr(10).join(hechos)}

Datos no confirmados o no disponibles:
- {", ".join(faltantes) if faltantes else "ninguno relevante"}

Reglas anti-alucinación (estrictas):
1. No inventes especialidades, platillos, precios, promociones, horarios, reseñas ni servicios que no aparezcan en los hechos confirmados.
2. Si no hay extracto del sitio web o el dato es escaso, redacta un mensaje breve y natural centrado en el giro ({p.categoria}) y en una propuesta de contacto/demo, sin fingir que revisaste detalles específicos del negocio.
3. Nunca menciones ni inventes URLs, dominios o correos que no estén en los hechos confirmados.
4. No dejes marcadores sin completar como [Nombre], [Empresa], [Enlace] o similares.
"""

    def generar_con_metricas(self, p: Prospecto) -> ResultadoGeneracion:
        inicio = time.perf_counter()
        response = self.client.models.generate_content(
            model=self.model_name,
            contents=self._construir_prompt(p),
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                response_mime_type="application/json",
                response_schema=PropuestaContacto,
                temperature=0.3,
            ),
        )
        latencia_ms = int((time.perf_counter() - inicio) * 1000)

        usage = getattr(response, "usage_metadata", None)
        input_tokens = getattr(usage, "prompt_token_count", None) if usage else None
        output_tokens = getattr(usage, "candidates_token_count", None) if usage else None

        try:
            propuesta = PropuestaContacto.model_validate_json(response.text)
        except Exception as exc:
            if "string_too_long" in str(exc):
                reintento_breve = self.client.models.generate_content(
                    model=self.model_name,
                    contents=(
                        self._construir_prompt(p)
                        + "\nIMPORTANTE: Sé más breve y conciso; el campo 'mensaje' debe tener menos de 600 caracteres."
                    ),
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        response_mime_type="application/json",
                        response_schema=PropuestaContacto,
                        temperature=0.2,
                    ),
                )
                propuesta = PropuestaContacto.model_validate_json(reintento_breve.text)
            else:
                raise

        return ResultadoGeneracion(
            propuesta=propuesta,
            prompt_version=PROMPT_VERSION,
            model_name=self.model_name,
            latencia_ms=latencia_ms,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )

    def generar_propuesta(self, p: Prospecto) -> PropuestaContacto:
        return self.generar_con_metricas(p).propuesta
    
def build_default_agent() -> OutreachAgent:
    if not settings.gemini_api_key:
        raise ValueError("Falta GEMINI_API_KEY en el entorno o archivo .env")
    return OutreachAgent(
        api_key=settings.gemini_api_key,
        model_name=settings.gemini_model,
    )