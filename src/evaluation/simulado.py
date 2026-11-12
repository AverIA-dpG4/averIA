"""Adaptador de ejemplo. NO consulta AverIA: devuelve respuestas fijas para probar el flujo."""
SIMULATED = True

RESPUESTAS = {
    "¿Qué hace el indicador verde del DX-1 durante el arranque?": "El indicador verde parpadea durante el arranque.",
    "¿Cuál es el paso 3 del procedimiento de apertura del DX-1?": "Vuelva a colocar la tapa lateral.",
}


def ask(pregunta):
    if pregunta == "¿Cuánto tarda el DX-1 en arrancar?":
        raise TimeoutError("tiempo de espera agotado (simulado)")
    return RESPUESTAS.get(pregunta, "No dispongo de información sobre esa consulta.")
