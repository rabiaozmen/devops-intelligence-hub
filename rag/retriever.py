# Raf görevlisi: soruya en çok benzeyen parçaları raftan getirir.
import sys

import chromadb
from langchain_ollama import OllamaEmbeddings

DB_DIR = "data/chroma"
COLLECTION = "devops_docs"

embedder = OllamaEmbeddings(model="nomic-embed-text-v2-moe")


def search(query: str, k: int = 3) -> list[dict]:
    client = chromadb.PersistentClient(path=DB_DIR)
    collection = client.get_collection(COLLECTION)

    # 1. Soruyu da sayıya çevir (parçalarla aynı modelle)
    query_vector = embedder.embed_query(query)

    # 2. Rafta bu sayılara en yakın k parçayı bul
    result = collection.query(query_embeddings=[query_vector], n_results=k)

    # 3. Parçaları etiketleriyle birlikte döndür
    return [
        {
            "text": text,
            "source": meta["source"],
            "section": meta["section"],
            "distance": round(dist, 3),  # küçük = daha benzer
        }
        for text, meta, dist in zip(
            result["documents"][0], result["metadatas"][0], result["distances"][0]
        )
    ]


if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "How do I fix a database connection timeout?"
    print(f"Soru: {question}\n")
    for i, hit in enumerate(search(question), 1):
        print(f"{i}. {hit['source']} -> {hit['section']}  (mesafe: {hit['distance']})")
