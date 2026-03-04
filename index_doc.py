from __future__ import annotations

import sys

from rag import WeaviateRag


def main() -> None:
    clear_existing = "--clear" in sys.argv
    print("Starting documentation indexing...")

    try:
        with WeaviateRag() as rag:
            total_chunks = rag.index_documents(clear_existing=clear_existing)
            print(f"Indexed {total_chunks} documentation chunks.")
    except Exception as exc:
        print("Indexing failed.")
        print(
            "Make sure Docker services are running and the optional weaviate-client dependency is installed."
        )
        print(f"Details: {exc}")


if __name__ == "__main__":
    main()
