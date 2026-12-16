from google import genai
from google.genai import types
from outreach_agent.agente.prompts import SYSTEM_PROMPT
from outreach_agent.agente.schemas import PropuestaContacto
from outreach_agent.config import settings
from outreach_agent.db.models import Prospecto


class OutreachAgent:
    def __init__(self, api_key: str, model_name: str):
        self.client = genai.Client(api_key=api_key)
        self.model_name = model_name

    def generar_propuesta(self, p: Prospecto) -> PropuestaContacto:
        user_prompt = f"""
{SYSTEM_PROMPT}

Datos del prospecto:
- Nombre: {p.nombre_negocio}
- Categoría: {p.categoria}
- Ciudad: {p.ciudad}
- Sitio web: {p.sitio_web or "No disponible"}
- Teléfono: {p.telefono or "No disponible"}
- Correo: {p.email or "No disponible"}
"""
        response = self.client.models.generate_content(
            model=self.model_name,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=PropuestaContacto,
                temperature=0.3,
            ),
        )
        return PropuestaContacto.model_validate_json(response.text)


def build_default_agent() -> OutreachAgent:
    if not settings.gemini_api_key:
        raise ValueError("Falta GEMINI_API_KEY en el entorno o archivo .env")
    return OutreachAgent(
        api_key=settings.gemini_api_key,
        model_name=settings.gemini_model,
    )
