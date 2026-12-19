import os
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from src.graph import build_onboarding_graph

load_dotenv()

def run_demo():
    app = build_onboarding_graph()
    config = {
        "configurable": {"thread_id": "demo-sintetico-001"},
        "metadata": {"estudiante": "Fernando Manzanares", "unidad": "U4-LangGraph-MCP"},
        "tags": ["onboarding-legal", "demo-cli"]
    }

    estado_inicial = {
        "expediente_id": "EXP-2026-001",
        "messages": [HumanMessage(content="Hola, adjunto mi INE vigente y mi Constancia de Situación Fiscal.")],
        "datos_candidato": {
            "nombre": "Mariana López Treviño",
            "curp": "LOTM940512MDFRRL09",
            "rfc": "LOTM940512ABC",
            "vigencia_anio": 2029,
            "puesto": "Arquitecta de Datos",
            "salario_mensual_mxn": 42000.0
        },
        "intentos_api": 0
    }

    print("--- 1. Ejecutando flujo hasta compuerta de aprobación humana ---")
    res = app.invoke(estado_inicial, config=config)
    print("Estado pausado (interrupt):", res.get("__interrupt__"))

    print("\n--- 2. Simulando aprobación del Coordinador de Relaciones Laborales ---")
    res_final = app.invoke(
        Command(resume={"approved": True, "aprobador": "Lic. Andrea Vega (Coord. RH)"}),
        config=config
    )
    print("Resultado final:", res_final["resultado_final"])

if __name__ == "__main__":
    run_demo()
