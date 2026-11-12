# config.py

from pathlib import Path

# Rutas
ROOT = Path(__file__).resolve().parent.parent
PDF_PATH = ROOT / "data/raw/ThermoDrive_HTM240_Alumnos_PDF/HTM240_Documentacion_Completa_Alumnos.pdf"
DB_PATH = str(ROOT / "data/processed/chroma_db")

# Chroma
COLLECTION_NAME = "manual_mecanica"

# Embeddings
MODEL_NAME = "BAAI/bge-m3"
BATCH_SIZE = 4

# Chunking
MAX_CHARS = 1500
CHUNK_OVERLAP = 200