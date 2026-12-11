# Kütüphaneci: dokümanları parçalar, sayıya çevirir, rafa (Chroma) dizer.
# Bir kez çalıştırılır. Doküman ekleyince/değiştirince tekrar çalıştır.
from pathlib import Path

import chromadb
from langchain_ollama import OllamaEmbeddings

DOCS_DIR = Path("data/documents")
DB_DIR = "data/chroma"
COLLECTION = "devops_docs"

embedder = OllamaEmbeddings(model="nomic-embed-text-v2-moe")


def split_into_chunks(path: Path) -> list[dict]:
    """Her '## ' başlığını ayrı bir parça yapar. Doküman başlığını her parçaya ekler."""
    lines = path.read_text(encoding="utf-8").splitlines()
    title = lines[0].lstrip("# ").strip() if lines else path.stem

    chunks, section, buffer = [], "Overview", []
    for line in lines[1:]:
        if line.startswith("## "):
            if "".join(buffer).strip():
                chunks.append((section, buffer))
            section, buffer = line[3:].strip(), []
        else:
            buffer.append(line)
    if "".join(buffer).strip():
        chunks.append((section, buffer))

    return [
        {
            "id": f"{path.stem}#{i}",
            "text": f"{title} - {sec}\n" + "\n".join(buf).strip(),
            # Kaynak etiketi: raporda "bu bilgi nereden geldi?" sorusunun cevabı
            "metadata": {"source": path.name, "title": title, "section": sec},
        }
        for i, (sec, buf) in enumerate(chunks)
    ]


def build_index():
    chunks = []
    for path in sorted(DOCS_DIR.glob("*.md")):
        chunks.extend(split_into_chunks(path))

    client = chromadb.PersistentClient(path=DB_DIR)
    # Her seferinde rafı sıfırdan kur (eski parçalar kalmasın)
    try:
        client.delete_collection(COLLECTION)
    except Exception:
        pass
    collection = client.create_collection(COLLECTION)

    vectors = embedder.embed_documents([c["text"] for c in chunks])
    collection.add(
        ids=[c["id"] for c in chunks],
        documents=[c["text"] for c in chunks],
        metadatas=[c["metadata"] for c in chunks],
        embeddings=vectors,
    )

    print(f"{len(chunks)} parça kütüphaneye eklendi:")
    for c in chunks:
        print(f"  - {c['metadata']['source']} -> {c['metadata']['section']}")


if __name__ == "__main__":
    build_index()
