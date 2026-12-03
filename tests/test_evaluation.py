"""Test the evaluator without network calls or credentials."""
import pytest

from src.evaluation.evaluate import safe_cell, run_evaluation, read_csv, summarize

QUESTIONS = "data/evaluation/example_simulated.csv"


def test_run_saves_answers_and_continues_after_an_error(tmp_path):
    output = run_evaluation(QUESTIONS, results_dir=tmp_path)
    assert output.parent.name.endswith("_simulated")
    rows = read_csv(output)
    assert len(rows) == 3
    assert rows[0]["respuesta_obtenida"] == "El indicador verde parpadea durante el arranque."
    assert rows[2]["error"].startswith("TimeoutError") and rows[2]["correcta"] == "no"


def test_summary_counts_reviewed_and_pending_answers(tmp_path):
    output = run_evaluation(QUESTIONS, results_dir=tmp_path)
    text = output.read_text(encoding="utf-8-sig").splitlines()
    text[1] += "si"  # la primera respuesta se marca como correcta; la segunda queda pendiente
    output.write_text("\n".join(text) + "\n", encoding="utf-8-sig")
    assert summarize(output) == {"correct": 1, "incorrect": 1, "errors": 1, "pending": 1}

    text[1] = text[1][:-2] + "quizá"
    output.write_text("\n".join(text) + "\n", encoding="utf-8-sig")
    with pytest.raises(ValueError):
        summarize(output)


def test_multiline_answers(tmp_path):
    input_file = tmp_path / "p.csv"
    input_file.write_text('pregunta;respuesta_esperada\n¿Uno?;"línea 1\nlínea 2"\n¿Dos?;b\n', encoding="utf-8")
    rows = read_csv(input_file)
    assert [f["respuesta_esperada"] for f in rows] == ["línea 1\nlínea 2", "b"]
    assert read_csv(run_evaluation(input_file, results_dir=tmp_path))[0]["respuesta_esperada"] == "línea 1\nlínea 2"


def test_rejects_csv_with_missing_columns(tmp_path):
    invalid_file = tmp_path / "malo.csv"
    invalid_file.write_text("pregunta,respuesta_esperada\nhola,adiós\n", encoding="utf-8")
    with pytest.raises(ValueError):
        read_csv(invalid_file)


def test_safe_cell_escapes_formulas():
    assert safe_cell('=HYPERLINK("http://x")') == '\'=HYPERLINK("http://x")'
    assert safe_cell("Parpadea.") == "Parpadea."


def test_runs_do_not_overwrite_each_other(tmp_path):
    a = run_evaluation(QUESTIONS, results_dir=tmp_path)
    b = run_evaluation(QUESTIONS, results_dir=tmp_path)
    assert a != b and a.exists() and b.exists()
