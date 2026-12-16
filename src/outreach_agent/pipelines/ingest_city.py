import time
from outreach_agent.config import settings
from outreach_agent.db.repository import ProspectoRepository
from outreach_agent.prospeccion.enrichment import enriquecer_prospecto
from outreach_agent.prospeccion.places_client import PlacesClient


def ingest_from_places(ciudad: str, giro: str, limite: int = 5) -> int:
    repo = ProspectoRepository(settings.database_url)
    api_key = getattr(settings, "google_places_api_key", None)
    client = PlacesClient(api_key=api_key)
    prospectos = client.buscar_por_ciudad_y_giro(
        ciudad=ciudad, giro=giro, limite=limite
    )

    count = 0
    for p in prospectos:
        p = enriquecer_prospecto(p)
        repo.upsert_prospecto(p)
        count += 1
        print(
            f"Guardado: {p.nombre_negocio} | Tel: {p.telefono} | Email: {p.email} | Web: {p.sitio_web}"
        )
        time.sleep(0.5)
    return count


if __name__ == "__main__":
    total = ingest_from_places(ciudad="Mérida", giro="restaurantes", limite=5)
    print(f"Total de restaurantes guardados en {settings.database_url}: {total}")