"""Preparar el índice compartido por la búsqueda híbrida y el chat web."""
import argparse
from pathlib import Path

from src.config import PDF_PATH
from src.text_to_vect import crear_base_vectorial


def main():
    parser = argparse.ArgumentParser(description='Indexa el PDF consolidado del corpus.')
    parser.add_argument('--pdf', type=Path, default=PDF_PATH)
    args = parser.parse_args()
    if not args.pdf.is_file():
        parser.error(f'No existe el PDF: {args.pdf}')
    crear_base_vectorial(args.pdf)


if __name__ == '__main__':
    main()
