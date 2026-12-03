"""Evaluate AverIA's answers against a set of questions.

The input is a semicolon-delimited CSV with Spanish column headings.
Each run writes a results CSV for manual review. An adapter module exposes
`ask(question: str) -> str` and may set `SIMULATED = True`.
"""

import argparse
import csv
import importlib
import secrets
import sys
from datetime import datetime
from pathlib import Path

INPUT_COLUMNS = ["pregunta", "respuesta_esperada"]
OUTPUT_COLUMNS = INPUT_COLUMNS + ["respuesta_obtenida", "error", "correcta"]
YES, NO = {"si", "sí"}, {"no"}
DEFAULT_ADAPTER = "src.evaluation.simulated:ask"


def read_csv(path, columns=INPUT_COLUMNS):
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        text = Path(path).read_text(encoding="cp1252")
    reader = csv.DictReader(text.splitlines(keepends=True), delimiter=";")
    rows = list(reader)
    missing = [column for column in columns if column not in (reader.fieldnames or [])]
    if missing:
        raise ValueError(f"{path}: faltan las columnas {missing} (separador ';')")
    for number, row in enumerate(rows, start=2):
        if not (row["pregunta"] or "").strip():
            raise ValueError(f"{path}: fila {number} sin pregunta")
    return rows


def safe_cell(value):
    """Keep spreadsheet software from interpreting the cell text as a formula."""
    return "'" + value if value[:1] in ("=", "+", "-", "@", "\t", "\r") else value


def run_evaluation(path, adapter=DEFAULT_ADAPTER, results_dir="results"):
    """Ask the adapter each question and return the path of the output CSV."""
    rows = read_csv(path)
    module_name, _, function_name = adapter.partition(":")
    module = importlib.import_module(module_name)
    ask = getattr(module, function_name or "ask")
    name = f"{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(3)}"
    if getattr(module, "SIMULATED", False):
        name += "_simulated"
    folder = Path(results_dir) / name
    folder.mkdir(parents=True, exist_ok=False)
    output = folder / "results.csv"
    with output.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=OUTPUT_COLUMNS, delimiter=";")
        writer.writeheader()
        for row in rows:
            result = {
                "pregunta": row["pregunta"], "respuesta_esperada": row["respuesta_esperada"],
                "respuesta_obtenida": "", "error": "", "correcta": "",
            }
            try:
                result["respuesta_obtenida"] = str(ask(row["pregunta"]))
            except Exception as error:
                result["error"] = f"{type(error).__name__}: {error}"
                result["correcta"] = "no"
            writer.writerow({key: safe_cell(value) for key, value in result.items()})
            file.flush()
    return output


def summarize(path):
    """Count the reviewed, failed and pending rows in an evaluation CSV."""
    rows = read_csv(path, OUTPUT_COLUMNS)
    totals = {"correct": 0, "incorrect": 0, "errors": 0, "pending": 0}
    for number, row in enumerate(rows, start=2):
        value = (row["correcta"] or "").strip().lower()
        if row["error"]:
            totals["errors"] += 1
        if value in YES:
            totals["correct"] += 1
        elif value in NO:
            totals["incorrect"] += 1
        elif not value:
            totals["pending"] += 1
        else:
            raise ValueError(f"{path}: fila {number}: 'correcta' debe ser si, no o vacío, no '{row['correcta']}'")
    return totals


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="python -m src.evaluation.evaluate")
    commands = parser.add_subparsers(required=True)
    run = commands.add_parser("run", aliases=["ejecutar"], help="Hace las preguntas del CSV y guarda las respuestas.")
    run.set_defaults(command="run")
    run.add_argument("questions")
    run.add_argument("--adapter", "--adaptador", default=DEFAULT_ADAPTER, help="módulo:función")
    summary = commands.add_parser("summary", aliases=["resumen"], help="Cuenta las respuestas correctas del CSV revisado.")
    summary.set_defaults(command="summary")
    summary.add_argument("results")
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            output = run_evaluation(args.questions, args.adapter)
            print(f"Respuestas guardadas en {output}")
            print("Rellena la columna 'correcta' con si/no y ejecuta 'summary'.")
        else:
            totals = summarize(args.results)
            reviewed = totals["correct"] + totals["incorrect"]
            percentage = f" ({totals['correct'] / reviewed:.0%})" if reviewed else ""
            print(f"Correctas: {totals['correct']} de {reviewed} revisadas{percentage}")
            print(f"Incorrectas: {totals['incorrect']} (de ellas, {totals['errors']} por error de ejecución)")
            print(f"Pendientes de revisar: {totals['pending']}")
    except (ValueError, FileNotFoundError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
