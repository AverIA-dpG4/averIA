"""Preparar el índice compartido por la búsqueda híbrida y el chat web."""
import argparse
from pathlib import Path

from src.chunking import TextChunker
from src.config import PROJECT_ROOT
from src.ingest import PDFIngestor
from src.text_to_vect import indexar_fragmentos

DEFAULT_CORPUS = PROJECT_ROOT / 'data/raw/ThermoDrive_HTM240_Alumnos_PDF'


def corpus_files(root):
    return sorted(
        path for path in root.rglob('*.pdf')
        if '00_Documentos_sustituidos' not in path.relative_to(root).parts
        and path.name != 'HTM240_Documentacion_Completa_Alumnos.pdf'
    )


def _preparar_paginas(pages):
    """Añade un nivel a los títulos para imitar la estructura del PDF consolidado.

    Los PDF individuales usan `#` para el documento y `##` para sus secciones;
    el chunker espera `##` y `###` respectivamente.
    """
    return [
        {
            **page,
            'text': '\n'.join(
                f'#{line}' if line.startswith('#') else line
                for line in page['text'].splitlines()
            ),
        }
        for page in pages
    ]


def _extraer_fragmentos(pdf_path):
    pdf_path = Path(pdf_path).expanduser().resolve(strict=True)
    pages = _preparar_paginas(PDFIngestor(str(pdf_path)).extract_pages())
    chunks = TextChunker().create_chunks(pages, source_file=str(pdf_path))
    if not chunks:
        raise ValueError(f'No se reconocieron documentos en {pdf_path}.')
    return pages, chunks


def main():
    parser = argparse.ArgumentParser(description='Indexa los PDF individuales del corpus.')
    parser.add_argument('--carpeta', type=Path, default=DEFAULT_CORPUS)
    args = parser.parse_args()

    root = args.carpeta
    if not root.is_dir():
        parser.error(f'No existe la carpeta: {root}')
    files = corpus_files(root)
    if not files:
        parser.error('No se encontraron PDF para indexar.')

    chunks = []
    paginas = 0
    for path in files:
        pages, fragments = _extraer_fragmentos(path)
        paginas += len(pages)
        chunks.extend(fragments)
        print(f'Preparado: {path.relative_to(root).as_posix()}', flush=True)

    cantidad = indexar_fragmentos(chunks, progreso=True)
    print(f'{len(files)} documentos, {paginas} páginas y {cantidad} fragmentos vectorizados.')


if __name__ == '__main__':
    main()
