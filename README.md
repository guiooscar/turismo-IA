# Turismo IA — Caso 2: Turismo y planificación de experiencias

**Integrante:** Oscar David Pinzón Guio *(desarrollo individual)*

---

## 1. Descripción y alcance

**Turismo IA** es una plataforma web inteligente de apoyo a la decisión para viajeros que desean planificar recorridos culturales, gastronómicos o de naturaleza en Colombia (con foco en Bogotá, Sabana Centro y Zipaquirá).

- **Propósito:** analizar solicitudes multimodales (texto e imagen opcional), validar su coherencia antes de planificar, consultar fuentes documentales propias mediante RAG y servicios geográficos reales, y proponer itinerarios verificables con trazabilidad completa y chat contextual persistente.
- **Alcance estricto:** herramienta **informativa y de apoyo a la decisión**. No procesa pagos, no realiza reservas hoteleras ni compras de tiquetes reales; cualquier guardado definitivo en base de datos requiere confirmación explícita del usuario.

---

## 2. Arquitectura implementada

```mermaid
flowchart TD
    UI["Interfaz Web (React + Vite)"] -->|"HTTP / JSON / FormData"| API["Backend REST (Flask)"]
    API --> ORCH["Orquestador Condicional (orchestrator.py)"]
    ORCH -->|"Paso 1: Validar entrada + imagen"| AG1["Agente 1: Validador Multimodal (validator_agent.py)"]
    AG1 -->|"JSON estricto"| LLM["Modelo IA (Gemini 2.5 Flash / Fallback)"]
    ORCH -->|"Si status != valido"| STOP["Detener flujo y pedir aclaraciones"]
    ORCH -->|"Si status == valido"| AG2["Agente 2: Planificador y Chat (planner_agent.py)"]
    AG2 -->|"Function Calling"| RAG["rag_tool.py (TF-IDF + Coseno)"]
    AG2 -->|"Function Calling"| GEO["geo_tool.py (Nominatim + OpenRouteService)"]
    RAG --> DATA["Fuentes: data/ + uploads/docs/ (.pdf, .txt, .csv)"]
    AG2 -->|"Itinerario propuesto"| ST["storage_tool.py (confirmed=0 -> confirmed=1)"]
    ORCH --> DB["Almacenamiento (SQLite: turismo.db)"]
    ST --> DB
    API --> DB
```

| Componente | Tecnología / Archivo | Responsabilidad real en el proyecto |
| :--- | :--- | :--- |
| **Interfaz Web** | React 19 + Vite + Leaflet + Lucide (`frontend/src/`) | 4 espacios: *Explorar*, *Mi viaje* (mapa + paradas + confirmación), *Asistente* y *Panel técnico*. |
| **Backend** | Python 3.13 + Flask (`backend/app.py`) | Expone API REST (`/api/health`, `/api/cases/*`, `/api/documents`, `/api/rag/search`, `/api/geo/route`) con CORS habilitado. |
| **Modelo de IA** | `google-genai` (`gemini-2.5-flash` con fallback automático a `gemini-3.5-flash-lite`) | Clasificación multimodal en JSON estricto, *function calling* autónomo para herramientas y chat contextual. |
| **Fuentes de conocimiento** | `data/` + `uploads/docs/` | Documentos iniciales precargados (`.csv`, `.txt`) más archivos `.pdf`, `.txt`, `.csv` subidos por el usuario. |
| **Herramientas** | `backend/tools/` (`rag_tool.py`, `geo_tool.py`, `storage_tool.py`) | Búsqueda RAG con citas exactas, geocodificación/rutas con respaldo Haversine y guardado verificable en 2 pasos. |
| **Agentes** | `backend/agents/` (`validator_agent.py`, `planner_agent.py`) | Agente 1 Validador Multimodal y Agente 2 Planificador / Chat Contextual. |
| **Orquestador** | `backend/orchestrator.py` | Coordina `process_tourism_case` (ramificación condicional) y `process_chat_turn` (memoria en SQLite). |
| **Almacenamiento** | SQLite (`backend/db.py` → `backend/data/turismo.db`) | Persiste las 5 tablas: `cases`, `documents`, `messages`, `itineraries` y `execution_logs`. |

---

## 3. Justificación del modelo de IA

Se seleccionó **Gemini 2.5 Flash** (`GEMINI_MODEL=gemini-2.5-flash`, con respaldo controlado hacia `gemini-3.5-flash-lite` si el endpoint reporta `404 NOT_FOUND` para claves nuevas):

- **Multimodalidad nativa:** permite enviar texto estructurado e imágenes (`types.Part.from_bytes`) en una sola llamada para que el Agente 1 extraiga hallazgos visuales (`image_findings`) y detecte contradicciones entre foto y texto sin requerir modelos OCR/visión separados.
- **Salida JSON estricta y *function calling*:** soporta `response_mime_type="application/json"` en el validador y declaraciones tipadas (`types.FunctionDeclaration`) en el planificador.
- **Latencia y costo:** la familia *Flash* ofrece tiempos de respuesta bajos adecuados para interacción web en tiempo real y un costo significativamente menor que modelos *Pro*, manteniendo calidad suficiente para extracción, validación y síntesis.
- **Disponibilidad y límites de uso:** ante eventuales límites de cuota o retiro de versión del modelo, los agentes encapsulan excepciones controladas (`ValidatorAgentError`, `PlannerAgentError`) sin exponer trazas internas al usuario.
- **Protección de credenciales:** todas las claves (`GEMINI_API_KEY`, `ORS_API_KEY`) residen únicamente en el archivo `.env` local (excluido por `.gitignore`) y nunca se envían al frontend.

---

## 4. Agentes especializados y orquestación

1. **Agente 1 — Validador Multimodal (`backend/agents/validator_agent.py`)**:
   - **Objetivo:** auditar la solicitud antes de gastar recursos en planificación.
   - **Entradas:** `description` (obligatoria), `location`, `budget`, `available_time`, `interests` e imagen opcional validada con Pillow.
   - **Salida JSON estricta:** `validation_status` (`valido`, `insuficiente`, `contradictorio`, `ajeno`), `reason`, `clarification_questions` y `extracted_data`.
2. **Agente 2 — Planificador y Chat Contextual (`backend/agents/planner_agent.py`)**:
   - **Objetivo:** construir itinerarios verificables y atender preguntas posteriores del caso.
   - **Herramientas disponibles:** `search_knowledge_base` y `get_place_and_route` mediante bucle controlado de *tool calling* (máx. 4 iteraciones).
   - **Regla de veracidad:** si `geo_tool` reporta `external_error` o `not_found`, registra `"No verificado"` en `distance_note` y añade una advertencia en `warnings` sin inventar datos.
3. **Orquestador condicional (`backend/orchestrator.py`)**:
   - `process_tourism_case`: ejecuta Agente 1 → persiste el caso y su log → **si `validation_status != "valido"`**, detiene el flujo (`orchestrator.branch_stop`), marca `"pendiente_aclaracion"` y devuelve preguntas de aclaración; **si `validation_status == "valido"`**, ejecuta Agente 2, registra cada traza en `execution_logs` y guarda la propuesta en SQLite con `confirmed = 0`.
   - `process_chat_turn`: carga contexto e historial desde SQLite, guarda el turno del usuario, ejecuta `run_contextual_chat`, registra herramientas usadas y persiste la respuesta con `sources_used`.

---

## 5. Herramientas y fuentes de conocimiento

- **`rag_tool.py` (`backend/tools/rag_tool.py`)**: extrae texto de `.txt` (UTF-8), `.csv` (filas convertidas en bloques con encabezados) y `.pdf` (`pypdf`), fragmenta en bloques de ~500 caracteres (solapamiento 80) y consulta similitud coseno TF-IDF (`scikit-learn`), filtrando resultados con `score > 0.05` y citando siempre el archivo `source`.
- **`geo_tool.py` (`backend/tools/geo_tool.py`)**: geocodifica con **Nominatim (OpenStreetMap)** enviando `User-Agent` desde `.env` (`timeout=8`) y calcula rutas con **OpenRouteService** (`timeout=10`, coordenadas `[lon, lat]`). Ante falta de `ORS_API_KEY`, timeouts o errores HTTP, retorna `status: "external_error"` junto con la distancia geodésica `fallback_haversine_km`.
- **`storage_tool.py` (`backend/tools/storage_tool.py`)**: flujo obligatorio en dos pasos: `propose_itinerary` inserta en `itineraries` con `confirmed = 0` y `confirm_and_save_itinerary` consolida `confirmed = 1` con `confirmed_at` y log verificable en `execution_logs` tras clic explícito del usuario.
- **Fuentes iniciales precargadas en `data/`**:
  - `data/destinos_turisticos.csv`: 11 destinos reales (Zipaquirá, Nemocón, Tocancipá, Guatavita, Puente de Boyacá, Bogotá) con presupuesto, duración, horario y descripción.
  - `data/guia_experiencias.txt`: guía práctica de clima, cierres de museos, rutas de medio día/día completo, transporte intermunicipal y gastronomía local.

---

## 6. Instrucciones de instalación y ejecución

### Requisitos previos
- Python 3.13+
- Node.js 20+ y npm

### Paso 1: Clonar y configurar variables de entorno
```powershell
git clone https://github.com/guiooscar/turismo-IA.git
cd turismo-IA
Copy-Item .env.example .env
```
Edita `.env` con tus claves reales (`GEMINI_API_KEY` y opcionalmente `ORS_API_KEY`).

### Paso 2: Instalar y levantar el Backend (`Flask`)
```powershell
python -m venv backend/venv
.\backend\venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\backend\venv\Scripts\python.exe backend\app.py
```
El backend quedará activo en `http://localhost:5000` (health check en `GET /api/health`).

### Paso 3: Instalar y levantar el Frontend (`React + Vite`)
En una segunda terminal desde la raíz del proyecto:
```powershell
npm --prefix frontend install
npm --prefix frontend run dev
```
Abre `http://localhost:5173/` en tu navegador.

---

## 7. Resultados de las pruebas (Fase 7)

Ejecución real de la suite completa con `.\backend\venv\Scripts\python.exe -m pytest tests -v -p no:cacheprovider`: **32 pruebas aprobadas (`32 passed in 5.30s`)** y compilación de frontend (`npm --prefix frontend run build`) sin errores ni advertencias (`0 warnings, 0 errors`).

| Archivo de prueba | Escenario cubierto | Cantidad | Resultado |
| :--- | :--- | :---: | :---: |
| `tests/test_validator_agent.py` | Estados `valido` (con imagen), `insuficiente`, `contradictorio`, `ajeno`, rechazos `400` y errores `502`/`503` | 9 | **PASSED** |
| `tests/test_rag_tool.py` | Indexación automática de `data/`, extracción `.pdf` (`pypdf`), subida `.txt`/`.csv`, búsqueda con `source` y rechazo `400` (`.exe`) | 4 | **PASSED** |
| `tests/test_geo_tool.py` | Geocodificación Nominatim, `not_found`, ruta ORS, timeout externo, fallo `503` con fallback Haversine y rechazo `400` | 6 | **PASSED** |
| `tests/test_persistence_and_storage.py` | Creación de 5 tablas SQLite, flujo `confirmed=0 -> 1`, persistencia tras reinicio y `404` en caso inexistente | 4 | **PASSED** |
| `tests/test_orchestrator_and_chat.py` | Ramificación condicional (detención vs planificación con herramientas) y chat contextual con memoria en SQLite | 3 | **PASSED** |
| `tests/test_end_to_end_phase7.py` | Pruebas integrales E2E: flujo multimodal completo, 3 estados no válidos, fallo externo geo con advertencia y recuperación tras reinicio | 6 | **PASSED** |
| **Total** | **Suite completa de backend + integración Fase 7** | **32** | **32 PASSED** |
