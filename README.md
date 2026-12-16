# Outreach Local Agent

Proyecto en Python para prospectar negocios locales, redactar borradores de contacto con IA y ejecutar un flujo controlado (`DRY_RUN=true` por defecto) con persistencia en SQLite.

## Estado actual del proyecto

- **Google Places API pendiente:** todavía no está conectada la API de Google Places; por ahora `PlacesClient` funciona en modo *fallback* cargando prospectos locales desde `data/sample_prospects.json`.
- **Modo seguro por defecto:** los envíos corren simulados con `DRY_RUN=true` para no disparar mensajes reales por accidente durante pruebas o desarrollo.
- **Flujo base funcionando:** ya está probado el ciclo completo de ingesta a SQLite (`outreach.db`), generación de borradores con modelo ligero, aprobación manual y simulación de envío con registro de eventos.
- **Pendientes** Contexto real y anti-alucinación, Guardrails y coherencia por canal, Trazabilidad y versionado de prompts, Evaluaciones (evals) y controles de salida

## Instrucciones

1. Tener instalado Python y `uv` (recomendado) o usar entorno virtual tradicional.
2. Copiar `.env.example` a `.env` y poner su propia `GEMINI_API_KEY`, manteniendo `DRY_RUN=true`.
3. Revisar que `data/sample_prospects.json` tenga los registros de prueba con los que se va a probar la ingesta.

## Inicio rápido

1. Crear entorno e instalar dependencias:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -e .
   ```
2. Ejecutar pruebas o scripts de borrador y envío.

### Ingestar los datos a SQLite
uv run python -m outreach_agent.pipelines.ingest_city

### Generar los borradores con el agente
uv run python -c "from outreach_agent.pipelines.draft_messages import run_draft_pipeline; run_draft_pipeline(limite=5)"

### Revisar y aprobar los borradores
uv run python -c "from outreach_agent.config import settings; from outreach_agent.db.repository import ProspectoRepository; repo = ProspectoRepository(settings.database_url); print('Aprobados:', repo.aprobar_borradores(limite=5))"

### Ejecutar el envío simulado y verificar registros
uv run python -m outreach_agent.pipelines.send_outreach