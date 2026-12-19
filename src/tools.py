import re
from typing import Dict, Any
from pydantic import BaseModel, Field, field_validator
from langchain_core.tools import tool

class IdentidadInput(BaseModel):
    nombre: str = Field(..., min_length=3, description="Nombre completo del candidato")
    curp: str = Field(..., description="CURP de 18 caracteres")
    vigencia_anio: int = Field(..., ge=2020, le=2036, description="Año de vigencia del INE")

    @field_validator("curp")
    @classmethod
    def validar_formato_curp(cls, v: str) -> str:
        v = v.strip().upper()
        if not re.match(r"^[A-Z]{4}\d{6}[HM][A-Z]{5}[A-Z0-9]{2}$", v):
            raise ValueError("Formato de CURP inválido. Debe contener 18 caracteres alfanuméricos válidos.")
        return v

class SatInput(BaseModel):
    rfc: str = Field(..., description="RFC de 13 caracteres (persona física)")
    simular_error_api: bool = Field(default=False, description="Bandera para pruebas de caída de API")

    @field_validator("rfc")
    @classmethod
    def validar_formato_rfc(cls, v: str) -> str:
        v = v.strip().upper()
        if not re.match(r"^[A-Z&Ñ]{4}\d{6}[A-Z0-9]{3}$", v):
            raise ValueError("Formato de RFC inválido para persona física (13 caracteres).")
        return v

class ContratoLftInput(BaseModel):
    nombre: str
    curp: str
    rfc: str
    puesto: str = Field(default="Desarrollador de Software")
    salario_mensual_mxn: float = Field(default=35000.0, gt=0)

@tool("validar_identidad_ine", args_schema=IdentidadInput)
def validar_identidad_ine(nombre: str, curp: str, vigencia_anio: int) -> Dict[str, Any]:
    """Herramienta propia: Valida la vigencia de la credencial INE contra Lista Nominal y consistencia de CURP."""
    if vigencia_anio < 2026:
        return {
            "estatus": "RECHAZADO",
            "motivo": f"Credencial INE vencida (vigencia {vigencia_anio}). Solicitar identificación vigente.",
            "lista_nominal": False
        }
    return {
        "estatus": "VALIDADO",
        "nombre_verificado": nombre.upper(),
        "curp_verificada": curp,
        "lista_nominal": True
    }

@tool("consultar_estatus_sat", args_schema=SatInput)
def consultar_estatus_sat(rfc: str, simular_error_api: bool = False) -> Dict[str, Any]:
    """Servicio externo 1 (Open Finance Fiscal): Verifica estatus de RFC activo y Opinión de Cumplimiento 32-D."""
    if simular_error_api:
        raise ConnectionError("HTTP 503 Service Unavailable: Portal del SAT temporalmente fuera de línea.")
    if rfc.endswith("NEG"):
        return {
            "estatus": "OBSERVADO",
            "rfc": rfc,
            "estatus_rfc": "ACTIVO",
            "opinion_cumplimiento": "NEGATIVO",
            "detalle": "Opinión de cumplimiento en sentido negativo. Requiere aclaración fiscal."
        }
    return {
        "estatus": "VALIDADO",
        "rfc": rfc,
        "estatus_rfc": "ACTIVO",
        "opinion_cumplimiento": "POSITIVO",
        "regimen": "605 - Sueldos y Salarios"
    }

@tool("generar_borrador_lft", args_schema=ContratoLftInput)
def generar_borrador_lft(nombre: str, curp: str, rfc: str, puesto: str, salario_mensual_mxn: float) -> Dict[str, Any]:
    """Genera de forma determinista el borrador de Contrato Individual de Trabajo conforme a la LFT."""
    clausulado = (
        f"CONTRATO INDIVIDUAL DE TRABAJO POR TIEMPO INDETERMINADO (LFT)\n"
        f"Trabajador: {nombre} | CURP: {curp} | RFC: {rfc}\n"
        f"Puesto: {puesto} | Salario Mensual Bruto: ${salario_mensual_mxn:,.2f} MXN\n"
        f"Cláusula Base: Sujeto a la Ley Federal del Trabajo vigente en México."
    )
    return {
        "estatus": "BORRADOR_LISTO",
        "requiere_aprobacion_humana": True,
        "documento_preview": clausulado
    }

def get_mcp_client_config() -> Dict[str, Any]:
    """Configuración del cliente MCP (Model Context Protocol) para firma NOM-151."""
    return {
        "nom151_signer": {
            "transport": "sse",
            "url": "https://mcp-legal-nom151.example.com/sse",
            "headers": {"Authorization": "Bearer ${MCP_TOKEN_FROM_ENV}"},
            "tools": ["mcp_emitir_contrato_nom151", "mcp_verificar_sello_tiempo"]
        }
    }

@tool("mcp_emitir_contrato_nom151")
def mcp_emitir_contrato_nom151(expediente_id: str, rfc: str, aprobado_por: str) -> Dict[str, Any]:
    """Herramienta expuesta por servidor MCP en línea: Emite el contrato a firma electrónica con constancia NOM-151."""
    if not aprobado_por:
        raise PermissionError("Bloqueo de seguridad: Se requiere el identificador del aprobador humano.")
    return {
        "estatus": "EMITIDO_NOM151",
        "expediente_id": expediente_id,
        "sello_nom151": f"NOM151-SHA256-{expediente_id}-VERIFIED",
        "aprobado_por": aprobado_por,
        "enlace_firma": f"https://app.mifiel.example.com/sign/{expediente_id}"
    }
