# Outreach Local Agent

Proyecto base en Python para prospectar negocios locales, generar borradores de contacto con IA y enviar mensajes de forma controlada (`DRY_RUN=true` por defecto).

## Inicio rápido

1. Crear entorno e instalar dependencias:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -e .
   ```
2. Copiar `.env.example` a `.env` y colocar tu `GEMINI_API_KEY`.
3. Ejecutar pruebas o scripts de borrador y envío.

## Ejecutar
### Ingestar los datos a SQLite
uv run python -m outreach_agent.pipelines.ingest_city

### Generar los borradores con el agente
uv run python -c "from outreach_agent.pipelines.draft_messages import run_draft_pipeline; run_draft_pipeline(limite=5)"

### Revisar y aprobar los borradores
uv run python -c "from outreach_agent.config import settings; from outreach_agent.db.repository import ProspectoRepository; repo = ProspectoRepository(settings.database_url); print('Aprobados:', repo.aprobar_borradores(limite=5))"

### Ejecutar el envío simulado y verificar registros
uv run python -m outreach_agent.pipelines.send_outreach