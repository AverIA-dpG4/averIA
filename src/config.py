# config.py

from pathlib import Path

# Rutas
PDF_PATH = "../data/raw/HTM240_Documentacion_Completa_Alumnos.pdf"
DB_PATH = "../data/processed/chroma_db"

# Chroma
COLLECTION_NAME = "manual_mecanica"

# Embeddings
MODEL_NAME = "BAAI/bge-m3"
BATCH_SIZE = 4

# Chunking
MAX_CHARS = 1500
CHUNK_OVERLAP = 200