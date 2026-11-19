"""Tests del evaluador (no evalúan AverIA). Sin red ni credenciales."""
import pytest

from src.evaluation.evaluar import celda, ejecutar, leer, resumen

PREGUNTAS = "data/evaluation/ejemplo_simulado.csv"


def test_ejecutar_guarda_respuestas_y_sigue_tras_error(tmp_path):
    salida = ejecutar(PREGUNTAS, resultados=tmp_path)
    assert salida.parent.name.endswith("_simulado")
    filas = leer(salida)
    assert len(filas) == 3
    assert filas[0]["respuesta_obtenida"] == "El indicador verde parpadea durante el arranque."
    assert filas[2]["error"].startswith("TimeoutError") and filas[2]["correcta"] == "no"


def test_resumen_cuenta_correctas_incorrectas_y_pendientes(tmp_path):
    salida = ejecutar(PREGUNTAS, resultados=tmp_path)
    texto = salida.read_text(encoding="utf-8-sig").splitlines()
    texto[1] += "si"  # la primera respuesta se marca como correcta; la segunda queda pendiente
    salida.write_text("\n".join(texto) + "\n", encoding="utf-8-sig")
    assert resumen(salida) == {"correctas": 1, "incorrectas": 1, "errores": 1, "pendientes": 1}

    texto[1] = texto[1][:-2] + "quizá"
    salida.write_text("\n".join(texto) + "\n", encoding="utf-8-sig")
    with pytest.raises(ValueError):
        resumen(salida)


def test_respuestas_de_varias_lineas(tmp_path):
    entrada = tmp_path / "p.csv"
    entrada.write_text('pregunta;respuesta_esperada\n¿Uno?;"línea 1\nlínea 2"\n¿Dos?;b\n', encoding="utf-8")
    filas = leer(entrada)
    assert [f["respuesta_esperada"] for f in filas] == ["línea 1\nlínea 2", "b"]
    assert leer(ejecutar(entrada, resultados=tmp_path))[0]["respuesta_esperada"] == "línea 1\nlínea 2"


def test_rechaza_csv_sin_columnas(tmp_path):
    malo = tmp_path / "malo.csv"
    malo.write_text("pregunta,respuesta_esperada\nhola,adiós\n", encoding="utf-8")
    with pytest.raises(ValueError):
        leer(malo)


def test_celda_neutraliza_formulas():
    assert celda('=HYPERLINK("http://x")') == '\'=HYPERLINK("http://x")'
    assert celda("Parpadea.") == "Parpadea."


def test_no_sobrescribe_ejecuciones(tmp_path):
    a = ejecutar(PREGUNTAS, resultados=tmp_path)
    b = ejecutar(PREGUNTAS, resultados=tmp_path)
    assert a != b and a.exists() and b.exists()
