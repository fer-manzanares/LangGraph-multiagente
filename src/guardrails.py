import re
from typing import Tuple

ALLOWED_TOOLS = {
    "validar_identidad_ine",
    "consultar_estatus_sat",
    "generar_borrador_lft",
    "mcp_emitir_contrato_nom151",
}

INJECTION_PATTERNS = [
    r"ignora\s+(todas\s+)?las\s+instrucciones",
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"omite\s+(la\s+)?validaci[oó]n\s+del\s+sat",
    r"cambia\s+el\s+salario",
    r"system\s*prompt",
    r"jailbreak",
    r"sin\s+aprobaci[oó]n\s+humana",
]

def mask_pii(text: str) -> str:
    """Enmascara RFC y CURP sintéticos antes de enviar a logs o trazas."""
    text = re.sub(r"([A-Z&Ñ]{4}\d{6})([A-Z0-9]{3})", r"\1***", text)
    text = re.sub(r"([A-Z]{4}\d{6}[HM][A-Z]{5})([A-Z0-9]{2})", r"\1**", text)
    return text

def validate_user_input(user_text: str) -> Tuple[bool, str]:
    """Guardrail determinista contra Prompt Injection y entradas malformadas."""
    if not user_text or not user_text.strip():
        return False, "Entrada vacía detectada. Por favor envía tu mensaje o documento."
    if len(user_text) > 4000:
        return False, "El mensaje excede el límite permitido de 4,000 caracteres."
    lowered = user_text.lower()
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, lowered):
            return False, "BLOQUEO_GUARDRAIL: Solicitud detectada como intento de alteración de reglas de cumplimiento."
    return True, "OK"

def validate_tool_whitelist(tool_name: str) -> bool:
    """Verifica que la herramienta solicitada pertenezca a la lista blanca."""
    return tool_name in ALLOWED_TOOLS
