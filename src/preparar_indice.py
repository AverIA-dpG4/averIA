"""Preparar el índice local antes de iniciar la aplicación."""
import argparse
from pathlib import Path

from src.main import create_app, preload_document

DEFAULT_CORPUS = Path('data/raw/ThermoDrive_HTM240_Alumnos_PDF')


def corpus_files(root):
    return sorted(p for p in root.rglob('*.pdf')
                  if '00_Documentos_sustituidos' not in p.relative_to(root).parts
                  and p.name != 'HTM240_Documentacion_Completa_Alumnos.pdf')


def main():
    parser = argparse.ArgumentParser(description='Carga los PDF del corpus en el índice local.')
    parser.add_argument('--carpeta', type=Path, default=DEFAULT_CORPUS)
    args = parser.parse_args()
    root = args.carpeta
    if not root.is_dir():
        parser.error(f'No existe la carpeta: {root}')
    files = corpus_files(root)
    if not files:
        parser.error('No se encontraron PDF para indexar.')
    app = create_app()
    for path in files:
        name = path.relative_to(root).as_posix()
        try:
            preload_document(app, name, path.read_bytes())
        except Exception as exc:
            raise SystemExit(f'No se pudo indexar {name}: {getattr(exc, "detail", str(exc))}') from None
        print(f'Preparado: {name}', flush=True)
    print(f'Índice preparado con {len(files)} documentos.')


if __name__ == '__main__':
    main()
