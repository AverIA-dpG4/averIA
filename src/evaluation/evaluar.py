"""Evalúa si AverIA responde correctamente a una batería de preguntas.

Entrada: CSV separado por ';' con las columnas pregunta;respuesta_esperada.
Salida: results/<fecha-hora>-<aleatorio>/resultados.csv con la respuesta obtenida y una
columna 'correcta' que una persona rellena con 'si' o 'no'.

Adaptador: módulo con ask(pregunta: str) -> str. Si declara SIMULATED = True,
la carpeta de resultados termina en '_simulado'.
"""
import argparse
import csv
import importlib
import secrets
import sys
from datetime import datetime
from pathlib import Path

ENTRADA = ["pregunta", "respuesta_esperada"]
SALIDA = ENTRADA + ["respuesta_obtenida", "error", "correcta"]
SI, NO = {"si", "sí"}, {"no"}


def leer(path, columnas=ENTRADA):
    try:
        texto = Path(path).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:  # CSV guardado por Excel sin UTF-8
        texto = Path(path).read_text(encoding="cp1252")
    reader = csv.DictReader(texto.splitlines(keepends=True), delimiter=";")  # conserva saltos dentro de comillas
    filas = list(reader)
    faltan = [c for c in columnas if c not in (reader.fieldnames or [])]
    if faltan:
        raise ValueError(f"{path}: faltan las columnas {faltan} (separador ';')")
    for n, fila in enumerate(filas, start=2):
        if not (fila["pregunta"] or "").strip():
            raise ValueError(f"{path}: fila {n} sin pregunta")
    return filas


def celda(valor):
    """Evita que Excel interprete como fórmula un texto que empieza por = + - @."""
    return "'" + valor if valor[:1] in ("=", "+", "-", "@", "\t", "\r") else valor


def ejecutar(path, adaptador="src.evaluation.simulado:ask", resultados="results"):
    """Hace cada pregunta al adaptador y guarda las respuestas. Devuelve la ruta del CSV de salida."""
    filas = leer(path)
    modulo, _, funcion = adaptador.partition(":")
    mod = importlib.import_module(modulo)
    ask = getattr(mod, funcion or "ask")
    nombre = f"{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(3)}"
    if getattr(mod, "SIMULATED", False):
        nombre += "_simulado"
    carpeta = Path(resultados) / nombre
    carpeta.mkdir(parents=True, exist_ok=False)  # nunca reutiliza una ejecución anterior
    salida = carpeta / "resultados.csv"
    with open(salida, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=SALIDA, delimiter=";")
        writer.writeheader()
        for fila in filas:
            out = {"pregunta": fila["pregunta"], "respuesta_esperada": fila["respuesta_esperada"],
                   "respuesta_obtenida": "", "error": "", "correcta": ""}
            try:
                out["respuesta_obtenida"] = str(ask(fila["pregunta"]))
            except Exception as e:  # un fallo no detiene las demás preguntas
                out["error"] = f"{type(e).__name__}: {e}"
                out["correcta"] = "no"
            writer.writerow({k: celda(v) for k, v in out.items()})
            f.flush()
    return salida


def resumen(path):
    """Cuenta correctas, incorrectas y pendientes de revisar en un resultados.csv."""
    filas = leer(path, SALIDA)
    total = {"correctas": 0, "incorrectas": 0, "errores": 0, "pendientes": 0}
    for n, fila in enumerate(filas, start=2):
        valor = (fila["correcta"] or "").strip().lower()
        if fila["error"]:
            total["errores"] += 1
        if valor in SI:
            total["correctas"] += 1
        elif valor in NO:
            total["incorrectas"] += 1
        elif not valor:
            total["pendientes"] += 1
        else:
            raise ValueError(f"{path}: fila {n}: 'correcta' debe ser si, no o vacío, no '{fila['correcta']}'")
    return total


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m src.evaluation.evaluar")
    sub = p.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("ejecutar", help="hace las preguntas del CSV y guarda las respuestas")
    e.add_argument("preguntas")
    e.add_argument("--adaptador", default="src.evaluation.simulado:ask", help="modulo:funcion")
    r = sub.add_parser("resumen", help="cuenta las respuestas correctas de un resultados.csv revisado")
    r.add_argument("resultados")
    args = p.parse_args(argv)
    try:
        if args.cmd == "ejecutar":
            salida = ejecutar(args.preguntas, args.adaptador)
            print(f"Respuestas guardadas en {salida}")
            print("Rellena la columna 'correcta' con si/no y ejecuta 'resumen'.")
        else:
            t = resumen(args.resultados)
            revisadas = t["correctas"] + t["incorrectas"]
            pct = f" ({t['correctas'] / revisadas:.0%})" if revisadas else ""
            print(f"Correctas: {t['correctas']} de {revisadas} revisadas{pct}")
            print(f"Incorrectas: {t['incorrectas']} (de ellas, {t['errores']} por error de ejecución)")
            print(f"Pendientes de revisar: {t['pendientes']}")
    except (ValueError, FileNotFoundError) as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
