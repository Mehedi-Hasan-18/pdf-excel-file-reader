"""
Turns raw PDF/Excel bytes into searchable chunks, embeds them, and
stores them in a local (in-memory, per-session) Chroma collection.
"""

import io
import uuid
import pdfplumber
import pandas as pd
import chromadb
from sentence_transformers import SentenceTransformer

CHUNK_SIZE = 1000  # characters per chunk
CHUNK_OVERLAP = 150


def extract_text_from_pdf(file_bytes: bytes) -> str:
    text_parts = []
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        for page_num, page in enumerate(pdf.pages, start=1):
            page_text = page.extract_text() or ""
            text_parts.append(f"[Page {page_num}]\n{page_text}")

            # Also pull tables as readable text
            for table in page.extract_tables():
                rows = ["\t".join(str(cell) if cell else "" for cell in row) for row in table]
                text_parts.append("[Table]\n" + "\n".join(rows))

    return "\n\n".join(text_parts)


def extract_text_from_excel(file_bytes: bytes) -> str:
    text_parts = []
    excel_file = pd.ExcelFile(io.BytesIO(file_bytes))
    for sheet_name in excel_file.sheet_names:
        df = excel_file.parse(sheet_name)
        text_parts.append(f"[Sheet: {sheet_name}]\n{df.to_markdown(index=False)}")
    return "\n\n".join(text_parts)


def chunk_text(text: str, source_name: str):
    """Split text into overlapping chunks, tagged with their source file."""
    chunks = []
    start = 0
    while start < len(text):
        end = start + CHUNK_SIZE
        chunk = text[start:end]
        if chunk.strip():
            chunks.append({"text": chunk, "source": source_name})
        start += CHUNK_SIZE - CHUNK_OVERLAP
    return chunks


class VectorStore:
    """Thin wrapper around an in-memory Chroma collection + local embedder."""

    def __init__(self):
        self.embedder = SentenceTransformer("all-MiniLM-L6-v2")
        self.client = chromadb.Client()
        self.collection = self.client.get_or_create_collection("drive_docs")

    def add_documents(self, chunks: list[dict]):
        if not chunks:
            return
        texts = [c["text"] for c in chunks]
        embeddings = self.embedder.encode(texts).tolist()
        ids = [str(uuid.uuid4()) for _ in chunks]
        metadatas = [{"source": c["source"]} for c in chunks]

        self.collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=texts,
            metadatas=metadatas,
        )

    def query(self, question: str, n_results: int = 6):
        query_embedding = self.embedder.encode([question]).tolist()
        results = self.collection.query(
            query_embeddings=query_embedding,
            n_results=n_results,
        )
        matches = []
        for doc, meta in zip(results["documents"][0], results["metadatas"][0]):
            matches.append({"text": doc, "source": meta["source"]})
        return matches

    def is_empty(self) -> bool:
        return self.collection.count() == 0
