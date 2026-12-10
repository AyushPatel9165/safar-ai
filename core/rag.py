from pathlib import Path
from typing import Any

import chromadb

ROOT_DIR = Path(__file__).resolve().parent.parent
GUIDES_DIR = ROOT_DIR / "data" / "guides"
CHROMA_DIR = ROOT_DIR / "chroma_db"
COLLECTION_NAME = "city_guides"
CHUNK_SIZE = 120
CHUNK_OVERLAP = 20


def _chunks(text: str) -> list[str]:
    words = text.split()
    chunks: list[str] = []
    start = 0
    while start < len(words):
        end = min(start + CHUNK_SIZE, len(words))
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start = end - CHUNK_OVERLAP
    return chunks


def build_index() -> int:
    guide_files = sorted(GUIDES_DIR.glob("*.md"))
    if not guide_files:
        raise FileNotFoundError(f"No city guides found in {GUIDES_DIR}")

    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    collection = client.get_or_create_collection(name=COLLECTION_NAME)
    existing_ids = collection.get()["ids"]
    if existing_ids:
        collection.delete(ids=existing_ids)

    documents: list[str] = []
    metadatas: list[dict[str, Any]] = []
    ids: list[str] = []
    for guide_file in guide_files:
        for index, chunk in enumerate(
            _chunks(guide_file.read_text(encoding="utf-8"))
        ):
            documents.append(chunk)
            metadatas.append(
                {"city": guide_file.stem, "source": guide_file.name, "chunk": index}
            )
            ids.append(f"{guide_file.stem.casefold()}-{index}")

    collection.add(ids=ids, documents=documents, metadatas=metadatas)
    return len(documents)


def search_guides(
    query: str, city: str | None = None, k: int = 3
) -> dict[str, Any]:
    if not isinstance(query, str) or not query.strip():
        return {"error": "Please enter a search query for city guides."}
    if not isinstance(k, int) or k < 1:
        return {"error": "k must be a positive integer."}

    try:
        client = chromadb.PersistentClient(path=str(CHROMA_DIR))
        collection = client.get_or_create_collection(name=COLLECTION_NAME)
        if collection.count() == 0:
            build_index()
            collection = client.get_or_create_collection(name=COLLECTION_NAME)
        if collection.count() == 0:
            return {"error": "City guides are temporarily unavailable."}

        where = {"city": city.strip().title()} if city and city.strip() else None
        matches = collection.query(
            query_texts=[query],
            n_results=k,
            where=where,
            include=["documents", "metadatas", "distances"],
        )
    except Exception:
        return {"error": "City guides are temporarily unavailable."}
    documents = matches.get("documents", [[]])[0] or []
    metadatas = matches.get("metadatas", [[]])[0] or []
    distances = matches.get("distances", [[]])[0] or []
    if not documents:
        return {"results": []}

    return {
        "results": [
            {
                "city": metadata["city"],
                "source": metadata["source"],
                "content": document,
                "distance": distances[index] if index < len(distances) else None,
            }
            for index, (document, metadata) in enumerate(zip(documents, metadatas))
        ]
    }
