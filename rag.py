from __future__ import annotations

import re
from pathlib import Path

try:
    import weaviate
    from weaviate.classes.config import Configure, DataType, Property
except ImportError:
    weaviate = None
    Configure = None
    DataType = None
    Property = None

DOCS_DIR = Path(__file__).resolve().parent / "docs"
TOKEN_PATTERN = re.compile(r"[a-zA-Z0-9_/-]+")


def tokenize(text: str) -> list[str]:
    return [token.lower() for token in TOKEN_PATTERN.findall(text)]


def chunk_text(text: str, chunk_size: int = 140, overlap: int = 30) -> list[str]:
    words = text.split()
    if not words:
        return []

    step = max(1, chunk_size - overlap)
    chunks = []
    for start in range(0, len(words), step):
        chunk = " ".join(words[start : start + chunk_size]).strip()
        if chunk:
            chunks.append(chunk)
    return chunks


def iter_markdown_documents(docs_dir: Path = DOCS_DIR):
    if not docs_dir.exists():
        return

    for path in sorted(docs_dir.glob("*.md")):
        yield path, path.read_text(encoding="utf-8", errors="ignore")


def search_markdown_docs(query: str, top_k: int = 3, docs_dir: Path = DOCS_DIR):
    query_terms = tokenize(query)
    if not query_terms:
        return []

    results = []
    for path, content in iter_markdown_documents(docs_dir):
        chunks = chunk_text(content)
        for chunk_id, chunk in enumerate(chunks):
            score = score_chunk(chunk, query_terms, query)
            if score <= 0:
                continue

            results.append(
                {
                    "content": chunk,
                    "filename": path.name,
                    "chunk_id": chunk_id,
                    "distance": round(1 / (1 + score), 4),
                    "score": score,
                }
            )

    results.sort(key=lambda item: (-item["score"], item["filename"], item["chunk_id"]))
    return results[:top_k]


def score_chunk(chunk: str, query_terms: list[str], raw_query: str) -> float:
    chunk_terms = tokenize(chunk)
    if not chunk_terms:
        return 0.0

    term_hits = sum(chunk_terms.count(term) for term in query_terms)
    unique_hits = len(set(chunk_terms) & set(query_terms))
    phrase_bonus = 2 if raw_query.lower() in chunk.lower() else 0
    starts_with_bonus = 1 if chunk.lower().startswith(raw_query.lower()) else 0

    return float(term_hits + unique_hits + phrase_bonus + starts_with_bonus)


class WeaviateRag:
    def __init__(self, docs_dir: str = "./docs", collection_name: str = "Documentation"):
        if weaviate is None:
            raise RuntimeError("weaviate-client is not installed.")

        self.docs_dir = Path(docs_dir)
        self.collection_name = collection_name
        self.weaviate_client = weaviate.connect_to_local()
        self._setup_collection()

    def _setup_collection(self) -> None:
        if self.weaviate_client.collections.exists(self.collection_name):
            return

        self.weaviate_client.collections.create(
            name=self.collection_name,
            vector_config=Configure.Vectors.text2vec_transformers(),
            properties=[
                Property(
                    name="content",
                    data_type=DataType.TEXT,
                    description="Documentation chunk content",
                ),
                Property(
                    name="filename",
                    data_type=DataType.TEXT,
                    description="Source filename",
                    skip_vectorization=True,
                ),
                Property(
                    name="chunk_id",
                    data_type=DataType.INT,
                    description="Chunk number within the source document",
                    skip_vectorization=True,
                ),
            ],
        )

    def index_documents(self, clear_existing: bool = False) -> int:
        if clear_existing and self.weaviate_client.collections.exists(self.collection_name):
            self.weaviate_client.collections.delete(self.collection_name)
            self._setup_collection()

        collection = self.weaviate_client.collections.get(self.collection_name)
        total_chunks = 0

        for path, content in iter_markdown_documents(self.docs_dir):
            chunks = chunk_text(content)
            with collection.batch.dynamic() as batch:
                for chunk_id, chunk in enumerate(chunks):
                    batch.add_object(
                        properties={
                            "content": chunk,
                            "filename": path.name,
                            "chunk_id": chunk_id,
                        }
                    )
                    total_chunks += 1

        return total_chunks

    def search(self, query: str, top_k: int):
        collection = self.weaviate_client.collections.get(self.collection_name)
        response = collection.query.near_text(
            query=query,
            limit=top_k,
            return_metadata=["distance"],
        )

        results = []
        for obj in response.objects:
            results.append(
                {
                    "content": obj.properties["content"],
                    "filename": obj.properties["filename"],
                    "chunk_id": obj.properties["chunk_id"],
                    "distance": obj.metadata.distance,
                }
            )
        return results

    def close(self) -> None:
        self.weaviate_client.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()
