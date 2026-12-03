"""Build and query AverIA's document index."""

import argparse
import json
from pathlib import Path

# Support both `python -m src.main` and `python src/main.py`.
if __package__ in (None, ""):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "src"

from .chunk_utils import ALL_VERSIONS
from .config import DB_PATH, PDF_PATH
from .search import format_results, hybrid_search
from .text_to_vect import extract_chunks, index_chunks, is_indexed


def main(argv=None):
    parser = argparse.ArgumentParser(description="Construye y consulta el índice documental de AverIA.")
    commands = parser.add_subparsers(required=True)
    for command, alias in (("index", "indexar"), ("search", "consultar"), ("run", "ejecutar")):
        cmd = commands.add_parser(command, aliases=[alias])
        cmd.set_defaults(command=command)
        cmd.add_argument("--db", type=Path, default=DB_PATH)
        if command != "search":
            cmd.add_argument("--pdf", type=Path, default=PDF_PATH)
            cmd.add_argument("--export-chunks", "--exportar-chunks", type=Path)
        if command == "index":
            cmd.add_argument("--if-needed", "--si-falta", action="store_true", help="Reutiliza el índice si el PDF sigue igual.")
        if command != "index":
            cmd.add_argument("question")
            cmd.add_argument("--top-k", type=int, default=5)
            cmd.add_argument("--version", choices=ALL_VERSIONS)
            cmd.add_argument("--include-replaced", "--incluir-sustituidos", action="store_true")
    args = parser.parse_args(argv)

    try:
        if args.command != "search":
            already_indexed = getattr(args, "if_needed", False) and is_indexed(args.pdf, args.db)
            if not already_indexed or args.export_chunks:
                pages, chunks = extract_chunks(args.pdf)
            if already_indexed:
                print(f"El PDF ya está indexado en {args.db}.")
            else:
                count = index_chunks(chunks, args.db, progress=True)
                print(f"{len(pages)} páginas y {count} fragmentos vectorizados en {args.db}.")
            if args.export_chunks:
                args.export_chunks.write_text(
                    json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8",
                )
        if args.command != "index":
            results = hybrid_search(
                args.question, top_k=args.top_k, db_path=args.db, version=args.version,
                include_replaced=args.include_replaced,
            )
            print(format_results(results))
    except (ValueError, OSError) as error:
        parser.exit(1, f"Error: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
