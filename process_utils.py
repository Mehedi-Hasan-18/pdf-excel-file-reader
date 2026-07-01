"""
Turns raw PDF/Excel bytes into searchable chunks, embeds them, and
keeps them in a simple in-memory list for similarity search.

No external vector database needed -- for a few hundred files this is
plenty fast, and it avoids deployment issues some hosts have with
sqlite-based vector DBs.
"""

import io
import numpy as np
import pdfplumber
import pandas as pd
from sentence_transformers import SentenceTransformer

CHUNK_SIZE = 1000  # characters per chunk
CHUNK_OVERLAP = 150


def extract_text_from_pdf(file_bytes: bytes) -> str:
    text_parts = []
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        for page_num, page in enumerate(pdf.pages, start=1):
            page_text = page.extract_text() or ""
            text_parts.append(f"[Page {page_num}]\n{page_text}")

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
    """
    Minimal in-memory vector store.

    Holds every chunk's embedding in a numpy matrix and finds the closest
    matches to a query with cosine similarity. No database, no server --
    just an array, which is why there's nothing to misconfigure.
    """

    def __init__(self):
        self.embedder = SentenceTransformer("all-MiniLM-L6-v2")
        self.chunks: list[dict] = []       # [{"text": ..., "source": ...}, ...]
        self.embeddings: np.ndarray | None = None  # shape: (n_chunks, dim), L2-normalized

    def add_documents(self, chunks: list[dict]):
        if not chunks:
            return
        texts = [c["text"] for c in chunks]
        new_embeddings = self.embedder.encode(texts, normalize_embeddings=True)

        self.chunks.extend(chunks)
        if self.embeddings is None:
            self.embeddings = new_embeddings
        else:
            self.embeddings = np.vstack([self.embeddings, new_embeddings])

    def query(self, question: str, n_results: int = 6):
        if self.is_empty():
            return []

        query_embedding = self.embedder.encode([question], normalize_embeddings=True)[0]

        # Cosine similarity == dot product, since embeddings are normalized
        scores = self.embeddings @ query_embedding
        top_indices = np.argsort(scores)[::-1][:n_results]

        return [self.chunks[i] for i in top_indices]

    def is_empty(self) -> bool:
        return self.embeddings is None or len(self.chunks) == 0