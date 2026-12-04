"""Measure ranked evidence or run the same demo cases through the chat API."""

import argparse
import getpass
import json
import re
from math import ceil
from pathlib import Path
from statistics import median
from time import perf_counter
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


DATASET = Path(__file__).resolve().parents[2] / "data/evaluation/thermodrive_demo.json"


def request_json(url, payload, token=""):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(url, json.dumps(payload).encode("utf-8"), headers)
    with urlopen(request, timeout=120) as response:
        return json.load(response)


def normalize(text):
    return " ".join(text.casefold().replace("–", "-").replace("−", "-").split())


def matching_ranks(sources, turn):
    targets = turn.get("evidence", [])
    revision = turn.get("evidence_revision")
    return [
        rank for rank, source in enumerate(sources, 1)
        if (revision is None or source.get("document_version") == revision)
        and any(
            source["doc_code"] == evidence["doc"]
            and normalize(evidence["contains"]) in normalize(source.get("excerpt") or "")
            for evidence in targets
        )
    ]


def retrieval(cases, top_k):
    from src.api import _retrieve_turn
    from src.chat_context import resolve_question
    from src.config import DB_PATH

    for case in cases:
        history = []
        for number, turn in enumerate(case["turns"], 1):
            question = turn["question"]
            context = resolve_question(question, history, case.get("vehicle_version"))
            history.append({"sender": "user", "content": question})
            if context.clarification or not turn.get("evidence"):
                continue
            started = perf_counter()
            sources = _retrieve_turn(context, index_path=DB_PATH, top_k=top_k)
            ranks = matching_ranks(sources, turn)
            yield {
                "case": f"{case['id']}/{number}",
                "latency_ms": round((perf_counter() - started) * 1000),
                "hit": bool(ranks),
                "reciprocal_rank": 1 / min(ranks) if ranks else 0,
                "passages": [
                    {key: source.get(key) for key in ("doc_code", "document_version", "page_start")}
                    for source in sources
                ],
            }


def chat(cases, base_url, email):
    password = getpass.getpass("Contraseña de la cuenta de evaluación: ")
    token = request_json(base_url + "/api/login", {"email": email, "password": password})["token"]
    for case in cases:
        conversation = request_json(
            base_url + "/api/conversations",
            {"title": "Ensayo AverIA " + case["id"], "vehicle_version": case.get("vehicle_version")},
            token,
        )
        url = f"{base_url}/api/conversations/{conversation['id']}/messages"
        for number, turn in enumerate(case["turns"], 1):
            started = perf_counter()
            result = {}
            error = None
            try:
                result = request_json(url, {"content": turn["question"]}, token)
            except HTTPError as exc:
                error = f"HTTP {exc.code}"
            except (URLError, TimeoutError) as exc:
                error = type(exc).__name__

            message = result.get("assistant_message", {})
            content = message.get("content", "")
            sources = message.get("sources", [])
            expected = turn["status"]
            status_ok = result.get("status") == expected
            content_ok = all(re.search(pattern, content, re.I) for pattern in turn.get("patterns", []))
            if expected != "answered":
                citations_ok = not sources
            elif groups := turn.get("citation_groups"):
                citations_ok = all(matching_ranks(sources, {"evidence": group}) for group in groups)
            elif turn.get("evidence"):
                citations_ok = bool(matching_ranks(sources, turn))
            else:
                citations_ok = bool(sources)
            yield {
                "case": f"{case['id']}/{number}",
                "latency_ms": round((perf_counter() - started) * 1000),
                "passed": status_ok and content_ok and citations_ok,
                "status_ok": status_ok,
                "patterns_ok": content_ok,
                "citations_ok": citations_ok,
                "expected_status": expected,
                "status": result.get("status"),
                "answer": content,
                "source_codes": [source["doc_code"] for source in sources],
                "error": error,
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["retrieval", "chat"])
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--with-pdf", action="store_true")
    parser.add_argument("--top-k", type=int, default=8)
    parser.add_argument("--url", default="http://127.0.0.1:8002")
    parser.add_argument("--email")
    args = parser.parse_args()
    if args.top_k < 1:
        parser.error("--top-k debe ser positivo")
    if args.mode == "chat" and not args.email:
        parser.error("--email es obligatorio en modo chat")

    cases = json.loads(args.dataset.read_text(encoding="utf-8"))
    cases = [case for case in cases if args.with_pdf or not case.get("requires_pdf")]
    runner = retrieval(cases, args.top_k) if args.mode == "retrieval" else chat(cases, args.url.rstrip("/"), args.email)
    rows = []
    try:
        for row in runner:
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
    except HTTPError as error:
        parser.exit(1, f"No se pudo iniciar la evaluación (HTTP {error.code}).\n")
    except URLError as error:
        parser.exit(1, f"No se pudo conectar con la API ({type(error).__name__}).\n")
    if not rows:
        parser.exit(1, "No hay casos evaluables.\n")

    durations = sorted(row["latency_ms"] for row in rows)
    summary = {"evaluated": len(rows), "p50_ms": median(durations), "p95_ms": durations[ceil(.95 * len(rows)) - 1]}
    if args.mode == "retrieval":
        summary[f"hit@{args.top_k}"] = sum(row["hit"] for row in rows) / len(rows)
        summary[f"mrr@{args.top_k}"] = sum(row["reciprocal_rank"] for row in rows) / len(rows)
        failed = any(not row["hit"] for row in rows)
    else:
        summary["status_accuracy"] = sum(row["status_ok"] for row in rows) / len(rows)
        summary["rule_pass_rate"] = sum(row["passed"] for row in rows) / len(rows)
        summary["errors"] = sum(row["error"] is not None for row in rows)
        failed = any(not row["passed"] for row in rows)
    print(json.dumps(summary, ensure_ascii=False))
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
