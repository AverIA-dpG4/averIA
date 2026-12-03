"""Return fixed example answers for testing the evaluation workflow."""
SIMULATED = True

ANSWERS = {
    "¿Qué hace el indicador verde del DX-1 durante el arranque?": "El indicador verde parpadea durante el arranque.",
    "¿Cuál es el paso 3 del procedimiento de apertura del DX-1?": "Vuelva a colocar la tapa lateral.",
}


def ask(question):
    if question == "¿Cuánto tarda el DX-1 en arrancar?":
        raise TimeoutError("tiempo de espera agotado (simulado)")
    return ANSWERS.get(question, "No dispongo de información sobre esa consulta.")
