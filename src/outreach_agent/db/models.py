from dataclasses import dataclass
from typing import Optional


@dataclass
class Prospecto:
    id: Optional[int]
    nombre_negocio: str
    ciudad: str
    categoria: str
    telefono: Optional[str] = None
    email: Optional[str] = None
    sitio_web: Optional[str] = None
    estado_contacto: str = "nuevo"
    asunto_borrador: Optional[str] = None
    mensaje_borrador: Optional[str] = None
    canal_sugerido: str = "email"
