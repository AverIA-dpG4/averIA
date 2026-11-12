from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PDF_PATH = (
    PROJECT_ROOT / "data/raw/ThermoDrive_HTM240_Alumnos_PDF"
    / "HTM240_Documentacion_Completa_Alumnos.pdf"
)
DB_PATH = PROJECT_ROOT / "data/processed/chroma_db"
COLLECTION_NAME = "manual_mecanica"
MODEL_NAME = "BAAI/bge-m3"
BATCH_SIZE = 4
MAX_CHARS = 1500
CHUNK_OVERLAP = 200
