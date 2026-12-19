import os
from typing import TypedDict, Annotated, List, Dict, Any, Optional
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import interrupt, Command
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from src.guardrails import validate_user_input, mask_pii
from src.tools import (
    validar_identidad_ine,
    consultar_estatus_sat,
    generar_borrador_lft,
    mcp_emitir_contrato_nom151,
)

class OnboardingState(TypedDict):
    expediente_id: str
    messages: Annotated[List[BaseMessage], lambda x, y: x + y]
    datos_candidato: Dict[str, Any]
    resultado_ine: Optional[Dict[str, Any]]
    resultado_sat: Optional[Dict[str, Any]]
    borrador_lft: Optional[Dict[str, Any]]
    aprobacion_humana: Optional[Dict[str, Any]]
    resultado_final: Optional[Dict[str, Any]]
    error_registrado: Optional[str]
    intentos_api: int

def nodo_guardrail_entrada(state: OnboardingState) -> Dict[str, Any]:
    last_msg = state["messages"][-1].content if state["messages"] else ""
    es_valido, motivo = validate_user_input(str(last_msg))
    if not es_valido:
        return {
            "error_registrado": motivo,
            "messages": [AIMessage(content=f"Alerta de cumplimiento: {motivo}")]
        }
    return {"error_registrado": None}

def ruta_post_guardrail(state: OnboardingState) -> str:
    if state.get("error_registrado"):
        return "fin_bloqueado"
    return "validar_documentos"

def nodo_validacion_documental_y_fiscal(state: OnboardingState) -> Dict[str, Any]:
    datos = state.get("datos_candidato", {})
    intentos = state.get("intentos_api", 0) + 1
    try:
        res_ine = validar_identidad_ine.invoke({
            "nombre": datos.get("nombre", ""),
            "curp": datos.get("curp", ""),
            "vigencia_anio": datos.get("vigencia_anio", 2028)
        })
        if res_ine.get("estatus") != "VALIDADO":
            return {
                "resultado_ine": res_ine,
                "error_registrado": res_ine.get("motivo"),
                "intentos_api": intentos,
                "messages": [AIMessage(content=f"Validación INE detenida: {res_ine.get('motivo')}")]
            }

        res_sat = consultar_estatus_sat.invoke({
            "rfc": datos.get("rfc", ""),
            "simular_error_api": datos.get("simular_error_api", False)
        })
        if res_sat.get("estatus") != "VALIDADO":
            return {
                "resultado_ine": res_ine,
                "resultado_sat": res_sat,
                "error_registrado": res_sat.get("detalle"),
                "intentos_api": intentos,
                "messages": [AIMessage(content=f"Validación SAT observada: {res_sat.get('detalle')}")]
            }

        borrador = generar_borrador_lft.invoke({
            "nombre": res_ine["nombre_verificado"],
            "curp": res_ine["curp_verificada"],
            "rfc": res_sat["rfc"],
            "puesto": datos.get("puesto", "Ingeniero de Software"),
            "salario_mensual_mxn": datos.get("salario_mensual_mxn", 35000.0)
        })

        return {
            "resultado_ine": res_ine,
            "resultado_sat": res_sat,
            "borrador_lft": borrador,
            "error_registrado": None,
            "intentos_api": intentos,
            "messages": [AIMessage(content="Validaciones INE y SAT exitosas. Borrador LFT listo para aprobación humana.")]
        }
    except Exception as exc:
        err_safe = mask_pii(str(exc))
        return {
            "error_registrado": err_safe,
            "intentos_api": intentos,
            "messages": [AIMessage(content=f"Falla técnica controlada (escalando a revisión): {err_safe}")]
        }

def ruta_post_validacion(state: OnboardingState) -> str:
    if state.get("error_registrado"):
        return "escalar_error"
    return "compuerta_humana"

def nodo_compuerta_humana(state: OnboardingState) -> Dict[str, Any]:
    """Detiene la ejecución mediante interrupt() antes de emitir contrato NOM-151."""
    decision = interrupt({
        "mensaje": "Aprobación requerida del Coordinador de Relaciones Laborales",
        "expediente_id": state["expediente_id"],
        "borrador": state["borrador_lft"]["documento_preview"],
        "rfc_enmascarado": mask_pii(state["resultado_sat"]["rfc"])
    })
    return {"aprobacion_humana": decision}

def ruta_post_aprobacion(state: OnboardingState) -> str:
    aprob = state.get("aprobacion_humana") or {}
    if aprob.get("approved") is True:
        return "emitir_mcp"
    return "rechazado_humano"

def nodo_emitir_contrato_mcp(state: OnboardingState) -> Dict[str, Any]:
    aprob = state["aprobacion_humana"]
    res_mcp = mcp_emitir_contrato_nom151.invoke({
        "expediente_id": state["expediente_id"],
        "rfc": state["resultado_sat"]["rfc"],
        "aprobado_por": aprob.get("aprobador", "Coordinador_RH")
    })
    return {
        "resultado_final": res_mcp,
        "messages": [AIMessage(content=f"Contrato emitido vía MCP NOM-151: {res_mcp['enlace_firma']}")]
    }

def nodo_escalamiento(state: OnboardingState) -> Dict[str, Any]:
    return {
        "resultado_final": {
            "estatus": "ESCALADO_HUMANO",
            "motivo": state.get("error_registrado", "Rechazo en compuerta humana")
        },
        "messages": [AIMessage(content="Expediente enviado a cola de atención humana.")]
    }

def build_onboarding_graph():
    builder = StateGraph(OnboardingState)
    builder.add_node("guardrail_entrada", nodo_guardrail_entrada)
    builder.add_node("validar_documentos", nodo_validacion_documental_y_fiscal)
    builder.add_node("compuerta_humana", nodo_compuerta_humana)
    builder.add_node("emitir_mcp", nodo_emitir_contrato_mcp)
    builder.add_node("escalamiento", nodo_escalamiento)

    builder.add_edge(START, "guardrail_entrada")
    builder.add_conditional_edges(
        "guardrail_entrada",
        ruta_post_guardrail,
        {"fin_bloqueado": END, "validar_documentos": "validar_documentos"}
    )
    builder.add_conditional_edges(
        "validar_documentos",
        ruta_post_validacion,
        {"escalar_error": "escalamiento", "compuerta_humana": "compuerta_humana"}
    )
    builder.add_conditional_edges(
        "compuerta_humana",
        ruta_post_aprobacion,
        {"emitir_mcp": "emitir_mcp", "rechazado_humano": "escalamiento"}
    )
    builder.add_edge("emitir_mcp", END)
    builder.add_edge("escalamiento", END)

    memory = MemorySaver()
    return builder.compile(checkpointer=memory)
