
import chromadb

from sentence_transformers import SentenceTransformer


DB_PATH = "chroma_db"
COLLECTION_NAME = "manual_mecanica"
MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"


def buscar_fragmentos(pregunta, top_k=5):
    # Cargar la base de datos persistente
    client = chromadb.PersistentClient(path=DB_PATH)

    collection = client.get_collection(
        name=COLLECTION_NAME
    )

    if collection.count() == 0:
        return []

    # Generar el embedding de la pregunta
    model = SentenceTransformer(MODEL_NAME)

    query_embedding = model.encode(
        pregunta,
        convert_to_numpy=True,
        normalize_embeddings=True
    ).tolist()

    # Recuperar los fragmentos más similares
    resultados = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, collection.count()),
        include=["documents", "metadatas", "distances"]
    )

    fragmentos = []

    for i, chunk_id in enumerate(resultados["ids"][0]):
        distancia = resultados["distances"][0][i]

        fragmentos.append({
            "chunk_id": chunk_id,
            "text": resultados["documents"][0][i],
            "metadata": resultados["metadatas"][0][i],
            "distance": float(distancia)
        })

    return fragmentos


if __name__ == "__main__":
    pregunta = input("Pregunta sobre el manual: ")

    resultados = buscar_fragmentos(pregunta)

    for resultado in resultados:
        print("\n" + "=" * 60)
        print(f"Fragmento: {resultado['chunk_id']}")
        print(f"Distancia: {resultado['distance']:.4f}")
        print(f"Metadatos: {resultado['metadata']}")
        print(resultado["text"])
