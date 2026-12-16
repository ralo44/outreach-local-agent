import json
from pathlib import Path
from typing import List, Optional
from outreach_agent.db.models import Prospecto
from outreach_agent.prospeccion.normalizer import normalizar_telefono_mx


class PlacesClient:
    """Cliente de prospección con modo fallback local (JSON) cuando no hay API key."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        fallback_json_path: str = "data/sample_prospects.json",
        timeout: float = 15.0,
    ):
        self.api_key = (api_key or "").strip() or None
        self.fallback_json_path = fallback_json_path
        self.timeout = timeout

    def _buscar_en_json_local(
        self, ciudad: str, giro: str, limite: int = 5
    ) -> List[Prospecto]:
        ruta = Path(self.fallback_json_path)
        if not ruta.exists():
            return []

        registros = json.loads(ruta.read_text(encoding="utf-8"))
        ciudad_norm = ciudad.strip().lower()
        giro_norm = giro.strip().lower()

        coincidencias: List[Prospecto] = []
        for item in registros:
            item_ciudad = str(item.get("ciudad", "")).strip().lower()
            item_giro = str(item.get("categoria", "")).strip().lower()

            # Filtra si coinciden ciudad y giro; si no hay coincidencias exactas, toma registros base
            if ciudad_norm and ciudad_norm not in item_ciudad:
                continue
            if giro_norm and giro_norm not in item_giro and "restaurante" not in item_giro:
                continue

            nombre = str(item.get("nombre_negocio", "")).strip()
            if not nombre:
                continue

            coincidencias.append(
                Prospecto(
                    id=None,
                    nombre_negocio=nombre,
                    ciudad=str(item.get("ciudad", ciudad)).strip(),
                    categoria=str(item.get("categoria", giro)).strip(),
                    telefono=normalizar_telefono_mx(item.get("telefono")),
                    email=item.get("email"),
                    sitio_web=item.get("sitio_web"),
                    estado_contacto="nuevo",
                )
            )
            if len(coincidencias) >= limite:
                break

        # Si el filtro fue muy estricto y no devolvió nada, regresa los primeros N del JSON
        if not coincidencias:
            for item in registros[:limite]:
                nombre = str(item.get("nombre_negocio", "")).strip()
                if not nombre:
                    continue
                coincidencias.append(
                    Prospecto(
                        id=None,
                        nombre_negocio=nombre,
                        ciudad=str(item.get("ciudad", ciudad)).strip(),
                        categoria=str(item.get("categoria", giro)).strip(),
                        telefono=normalizar_telefono_mx(item.get("telefono")),
                        email=item.get("email"),
                        sitio_web=item.get("sitio_web"),
                        estado_contacto="nuevo",
                    )
                )

        return coincidencias

    def buscar_por_ciudad_y_giro(
        self, ciudad: str, giro: str, limite: int = 5
    ) -> List[Prospecto]:
        if not self.api_key:
            return self._buscar_en_json_local(
                ciudad=ciudad, giro=giro, limite=limite
            )

        raise NotImplementedError(
            "Conecta aquí tu llamada HTTP a la API externa cuando tengas API key configurada."
        )