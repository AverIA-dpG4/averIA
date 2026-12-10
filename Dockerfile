FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TOKENIZERS_PARALLELISM=false \
    OMP_NUM_THREADS=2 \
    HF_HUB_DISABLE_XET=1 \
    HF_HOME=/cache/huggingface

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.9.1 \
    && python -m pip install --no-cache-dir -r requirements.txt \
    && python -m pip check

COPY src/*.py ./src/
COPY src/database/*.py src/database/schema.sql ./src/database/
COPY src/evaluation/*.py ./src/evaluation/
COPY data/raw/ ./data/raw/
COPY data/evaluation/thermodrive_demo.json ./data/evaluation/

RUN useradd --create-home --uid 10001 averia \
    && install -d -o averia -g averia /state /cache/huggingface
ENV AVERIA_DB=/state/averia.db \
    AVERIA_CHROMA_PATH=/state/chroma \
    AVERIA_DOCUMENTS_PATH=/state/documents
USER averia
EXPOSE 8002
CMD ["sh", "-c", "python -m src.main index --if-needed && exec python -m uvicorn src.api:app --host 0.0.0.0 --port 8002 --workers 1"]
