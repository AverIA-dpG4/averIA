"""Punto de entrada para construir y consultar el índice de AverIA."""
import argparse
import json
from pathlib import Path

# Permite tanto `python -m src.main` como `python src/main.py`.
if __package__ in (None, ""):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "src"

from .chunk_utils import ALL_VERSIONS
from .config import DB_PATH, PDF_PATH
from .search import buscar_hibrido_sklearn, formatear_resultados
from .text_to_vect import extraer_fragmentos, indexar_fragmentos


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="accion", required=True)
    for accion in ("indexar", "consultar", "ejecutar"):
        cmd = commands.add_parser(accion)
        cmd.add_argument("--db", type=Path, default=DB_PATH)
        if accion != "consultar":
            cmd.add_argument("--pdf", type=Path, default=PDF_PATH)
            cmd.add_argument("--exportar-chunks", type=Path)
        if accion != "indexar":
            cmd.add_argument("pregunta")
            cmd.add_argument("--top-k", type=int, default=5)
            cmd.add_argument("--version", choices=ALL_VERSIONS)
            cmd.add_argument("--incluir-sustituidos", action="store_true")
    args = parser.parse_args(argv)

    try:
        if args.accion != "consultar":
            pages, chunks = extraer_fragmentos(args.pdf)
            cantidad = indexar_fragmentos(chunks, args.db, progreso=True)
            print(f"{len(pages)} páginas y {cantidad} fragmentos vectorizados en {args.db}.")
            if args.exportar_chunks:
                args.exportar_chunks.write_text(
                    json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8",
                )
        if args.accion != "indexar":
            resultados = buscar_hibrido_sklearn(
                args.pregunta, top_k=args.top_k, db_path=args.db, version=args.version,
                incluir_sustituidos=args.incluir_sustituidos,
            )
            print(formatear_resultados(resultados))
    except (ValueError, OSError) as error:
        parser.exit(1, f"Error: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
