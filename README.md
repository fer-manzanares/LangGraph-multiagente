# Proyecto 4: Sistema Multiagente de Alta y Cumplimiento Contractual Legal (LangGraph + MCP + LangSmith)

**Estudiante:** Fernando Manzanares González  
**Curso:** Intel – AI for Future Workforce (Agentic AI) · Unidad 4  

## Arquitectura General
Sistema multiagente con estado persistente (`MemorySaver` / `SqliteSaver`) construido en **LangGraph**, conectado a:
1. **Herramienta propia (`validar_identidad_ine`):** Valida formato, vigencia y consistencia de datos extraídos de INE y comprobante de domicilio (simulando MetaMap/Truora).
2. **Servicio Externo 1 (`consultar_estatus_sat`):** Consulta estatus de RFC y Opinión de Cumplimiento 32-D (simulando Finerio Connect/Palenca con manejo de errores y timeouts).
3. **Servicio Externo 2 vía Servidor MCP en línea (`mcp_nom151_signer`):** Se conecta mediante `langchain-mcp-adapters` a un servidor MCP para preparar el borrador contractual LFT y emitir el sello NOM-151 tras aprobación humana.
4. **Compuerta de Aprobación Humana (`interrupt`):** Detiene el grafo antes de emitir el contrato a firma electrónica irreversible.
5. **Trazabilidad y Guardrails (`LangSmith` + `GuardrailInputOutput`):** Lista blanca de herramientas, bloqueo de inyección de prompt, enmascaramiento de PII y etiquetas/metadatos en LangSmith.

## Instalación paso a paso (carpeta limpia)

1. Clonar el repositorio y entrar al directorio:
   ```bash
   git clone <URL_DEL_REPOSITORIO>
   cd proyecto4_onboarding_langgraph
   ```

2. Crear y activar entorno virtual:
   ```bash
   python -m venv .venv
   # En Linux/macOS:
   source .venv/bin/activate
   # En Windows:
   .venv\Scripts\activate
   ```

3. Instalar dependencias fijadas:
   ```bash
   pip install -r requirements.txt
   ```

4. Configurar variables de entorno:
   ```bash
   cp .env.example .env
   # Editar .env con tu llave gratuita de Google Gemini (GOOGLE_API_KEY) y LangSmith (LANGCHAIN_API_KEY)
   ```

5. Ejecutar el agente en modo interactivo o correr la suite de 9 pruebas:
   ```bash
   python -m src.main
   pytest tests/test_cases.py -v
   ```
