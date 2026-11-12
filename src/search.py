from functools import lru_cache

import chromadb
from chromadb.config import Settings
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

if __package__:
    from .config import DB_PATH, COLLECTION_NAME, MODEL_NAME
else:
    from config import DB_PATH, COLLECTION_NAME, MODEL_NAME


@lru_cache(maxsize=1)
def get_embedding_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL_NAME)


def buscar_hibrido_sklearn(pregunta, top_k=5, k_fusion=60, *, collection=None, model=None, max_distance=None):
    if collection is None:
        client = chromadb.PersistentClient(path=DB_PATH, settings=Settings(anonymized_telemetry=False))
        try:
            collection = client.get_collection(name=COLLECTION_NAME)
        except chromadb.errors.NotFoundError:
            print("La colección no existe o está vacía.")
            return []

    total_docs = collection.count()
    if total_docs == 0:
        return []

    # 1. Obtener todos los documentos y metadatos de ChromaDB
    data = collection.get(include=["documents", "metadatas"])
    ids = data["ids"]
    documents = data["documents"]
    metadatas = data["metadatas"]

    # --- BÚSQUEDA LÉXICA (TF-IDF con Scikit-learn) ---
    vectorizer = TfidfVectorizer()
    tfidf_matrix_docs = vectorizer.fit_transform(documents)
    tfidf_matrix_query = vectorizer.transform([pregunta])
    
    # Calcular similitud de Coseno entre la pregunta y todos los documentos usando TF-IDF
    tfidf_scores = cosine_similarity(tfidf_matrix_query, tfidf_matrix_docs).flatten()
    tfidf_ranking = sorted(range(len(tfidf_scores)), key=lambda i: tfidf_scores[i], reverse=True)

    # --- BÚSQUEDA SEMÁNTICA (Vectores con ChromaDB) ---
    if model is None:
        model = get_embedding_model()
    query_embedding = model.encode(
        pregunta,
        convert_to_numpy=True,
        normalize_embeddings=True
    )
    query_embedding = list(map(float, query_embedding))

    vector_resultados = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, total_docs),
        include=["documents", "metadatas", "distances"]
    )
    
    vector_ids = vector_resultados["ids"][0]
    if max_distance is not None:
        vector_ids = [
            doc_id for doc_id, distance in zip(vector_ids, vector_resultados["distances"][0], strict=True)
            if distance <= max_distance
        ]
        tfidf_ranking = [idx for idx in tfidf_ranking if tfidf_scores[idx] > 0]
    vector_ranking_indices = [ids.index(vid) for vid in vector_ids if vid in ids]

    # --- FUSIÓN DE RANKINGS (Reciprocal Rank Fusion - RRF) ---
    rrf_scores = {}

    # Puntuar resultados semánticos (Vectores)
    for rank, idx in enumerate(vector_ranking_indices):
        doc_id = ids[idx]
        rrf_scores[doc_id] = rrf_scores.get(doc_id, 0.0) + 1.0 / (k_fusion + (rank + 1))

    # Puntuar resultados léxicos (TF-IDF)
    for rank, idx in enumerate(tfidf_ranking[:top_k]):
        doc_id = ids[idx]
        rrf_scores[doc_id] = rrf_scores.get(doc_id, 0.0) + 1.0 / (k_fusion + (rank + 1))

    # Ordenar los documentos finales por su puntaje RRF combinado
    sorted_fusion = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]

    # --- CONSTRUIR SALIDA ---
    fragmentos = []
    for doc_id, score in sorted_fusion:
        idx = ids.index(doc_id)
        fragmentos.append({
            "chunk_id": doc_id,
            "text": documents[idx],
            "metadata": metadatas[idx],
            "rrf_score": float(score)
        })

    return fragmentos


def question():

    pregunta = input("Pregunta sobre el manual (Híbrido Sklearn): ")
    resultados = buscar_hibrido_sklearn(pregunta)

    if not resultados:
        print("No se encontraron resultados.")

    for resultado in resultados:
        print("\n" + "=" * 60)
        print(f"Fragmento: {resultado['chunk_id']}")
        print(f"Score RRF Híbrido: {resultado['rrf_score']:.4f}")
        print(f"Metadatos: {resultado['metadata']}")
        print(resultado["text"])