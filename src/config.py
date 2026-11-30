import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")
PDF_PATH = (
    PROJECT_ROOT / "data/raw/ThermoDrive_HTM240_Alumnos_PDF"
    / "HTM240_Documentacion_Completa_Alumnos.pdf"
)
DB_PATH = Path(os.getenv("AVERIA_CHROMA_PATH") or PROJECT_ROOT / "data/processed/chroma_db").expanduser()
DOCUMENTS_PATH = Path(os.getenv("AVERIA_DOCUMENTS_PATH") or PROJECT_ROOT / "data/app/documents").expanduser()
COLLECTION_NAME = "manual_mecanica"
MODEL_NAME = "BAAI/bge-m3"
MODEL_REVISION = "5617a9f61b028005a4858fdac845db406aefb181"
BATCH_SIZE = 4
MAX_CHARS = 1500
CHUNK_OVERLAP = 200
