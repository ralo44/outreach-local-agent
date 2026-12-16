from typing import Literal
from pydantic import BaseModel, Field


class PropuestaContacto(BaseModel):
    canal_recomendado: Literal["email", "whatsapp"]
    asunto: str = Field(max_length=100)
    mensaje: str = Field(max_length=700)
    motivo: str = Field(max_length=240)
