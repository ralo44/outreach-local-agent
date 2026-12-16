# Outreach Local Agent

Proyecto en Python para prospectar negocios locales, redactar borradores de contacto con IA y ejecutar un flujo controlado (`DRY_RUN=true` por defecto) con persistencia en SQLite.

## Estado actual del proyecto

- **Google Places API pendiente:** todavía no está conectada la API de Google Places; por ahora `PlacesClient` funciona en modo *fallback* cargando prospectos locales desde `data/sample_prospects.json`.
- **Modo seguro por defecto:** los envíos corren simulados con `DRY_RUN=true` para no disparar mensajes reales por accidente durante pruebas o desarrollo.
- **Flujo base funcionando:** ya está probado el ciclo completo de ingesta a SQLite (`outreach.db`), generación de borradores con modelo ligero, aprobación manual y simulación de envío con registro de eventos.

## Instrucciones

1. Tener instalado Python y `uv` (recomendado) o usar entorno virtual tradicional.
2. Copiar `.env.example` a `.env` y poner su propia `GEMINI_API_KEY`, manteniendo `DRY_RUN=true`.
3. Revisar que `data/sample_prospects.json` tenga los registros de prueba con los que se va a probar la ingesta.

## Pipeline de generación con LLM, guardrails y trazabilidad

El flujo de generación de borradores combina enriquecimiento web, generación estructurada con Gemini, validación por *guardrails* y registro de métricas en SQLite, operando en modo seguro (`DRY_RUN`).

### Componentes principales
- **Enriquecimiento web:** extrae contexto (`resumen_web`) del sitio del prospecto cuando está disponible para alimentar el *prompt* sin inventar datos.
- **Agente LLM (`google-genai`):** genera propuestas estructuradas (`PropuestaContacto`) siguiendo instrucciones del sistema versionadas (`PROMPT_VERSION`) y reglas estrictas de apego a hechos confirmados, con reintentos ante errores transitorios.
- **Guardrails y contratos:** normaliza y valida canales (`email` / `whatsapp`), verifica datos de contacto disponibles, controla longitudes, elimina o retiene salidas inválidas y evita *placeholders* o datos no confirmados.
- **Observabilidad (`trazas_generacion`):** registra en SQLite la versión de *prompt*, modelo, canal sugerido/final, presencia de resumen web, reintentos, latencia en ms, *tokens* de entrada/salida, estado de guardrails y errores.

### Evaluaciones (*Evals*) con Golden Dataset
- `evals/golden_dataset.json`: batería de escenarios controlados (con/sin web, faltantes de teléfono/correo, canales y términos prohibidos).
- `evals/run_evals.py`: ejecuta el agente y los *guardrails* contra el *golden dataset* sin alterar la base de datos operativa y genera reportes JSON en `evals/reportes/`.

### Ejecución local (`DRY_RUN`)
```bash
# Generar borradores de prueba sobre prospectos pendientes
uv run python -c "from outreach_agent.pipelines.draft_messages import run_draft_pipeline; run_draft_pipeline(limite=5)"

# Correr evaluaciones del golden dataset
uv run python evals/run_evals.py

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