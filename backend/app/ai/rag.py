"""RBAC-filtered Semantic Search & RAG Pipeline using LangChain + ChromaDB.

Graceful Fallback Mode:
- If OPENAI_API_KEY is set, uses OpenAI embeddings + ChatOpenAI (gpt-4o-mini).
- If no API key is set, uses a deterministic local hashing embedding vector
  (powered by NumPy/SHA-256 token projection — zero large model downloads) and
  generates grounded extractive answers directly from top cited chunks.

Security Guarantee:
- Every ChromaDB query passes `where={"sensitivity": {"$in": allowed_levels}}`.
  Unauthorized documents are filtered out BEFORE context reaches the LLM.
"""

import hashlib
import math
import re
from typing import Optional

import chromadb
import numpy as np
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.config import get_settings

settings = get_settings()

COLLECTION_NAME = "auditlens_documents"
LOCAL_EMBED_DIM = 256


class LocalHashEmbeddingFunction:
    """Lightweight deterministic embedding function for offline/demo mode.

    Maps lowercase word tokens and bigrams into a fixed 256-dim normalized
    vector using SHA-256 feature hashing. Cosine similarity works reliably
    for keyword and topical matching without downloading heavy models.
    """

    def __init__(self, dim: int = LOCAL_EMBED_DIM):
        self.dim = dim

    def _embed_text(self, text: str) -> list[float]:
        vec = np.zeros(self.dim, dtype=np.float32)
        tokens = re.findall(r"[a-z0-9]{2,}", text.lower())
        if not tokens:
            return vec.tolist()

        # Combine unigrams and bigrams for richer phrase similarity
        features = list(tokens) + [
            f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1)
        ]
        for feat in features:
            digest = hashlib.sha256(feat.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "big") % self.dim
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[idx] += sign

        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec /= norm
        return vec.tolist()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_text(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed_text(text)


def _get_embedder():
    """Return OpenAI embeddings if configured, else local hashing fallback."""
    if settings.llm_enabled:
        try:
            from langchain_openai import OpenAIEmbeddings
            return OpenAIEmbeddings(api_key=settings.OPENAI_API_KEY)
        except Exception:
            pass
    return LocalHashEmbeddingFunction()


def _get_collection():
    """Connect to the persistent ChromaDB collection."""
    client = chromadb.PersistentClient(path=str(settings.CHROMA_DIR))
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def chunk_text(text: str, chunk_size: int = 650, chunk_overlap: int = 120) -> list[str]:
    """Split document text into overlapping chunks via LangChain splitter."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = [c.strip() for c in splitter.split_text(text) if c.strip()]
    return chunks or ([text.strip()] if text.strip() else [])


def index_document(
    document_id: int,
    title: str,
    category: str,
    sensitivity: str,
    text: str,
) -> int:
    """Chunk, embed, and store a document in ChromaDB with RBAC metadata."""
    chunks = chunk_text(text)
    if not chunks:
        return 0

    collection = _get_collection()
    # Remove any older chunks for this document before re-indexing
    delete_document_vectors(document_id)

    embedder = _get_embedder()
    embeddings = embedder.embed_documents(chunks)

    ids = [f"doc_{document_id}_chunk_{i}" for i in range(len(chunks))]
    metadatas = [
        {
            "document_id": int(document_id),
            "title": title,
            "category": category,
            "sensitivity": sensitivity,
            "chunk_index": i,
        }
        for i in range(len(chunks))
    ]

    collection.add(
        ids=ids,
        documents=chunks,
        embeddings=embeddings,
        metadatas=metadatas,
    )
    return len(chunks)


def delete_document_vectors(document_id: int) -> None:
    """Remove all indexed chunks associated with a document ID."""
    collection = _get_collection()
    try:
        collection.delete(where={"document_id": int(document_id)})
    except Exception:
        pass


def semantic_search(
    query: str,
    allowed_sensitivities: list[str],
    top_k: int = 5,
) -> list[dict]:
    """Query ChromaDB strictly filtered by the user's allowed sensitivity tiers."""
    collection = _get_collection()
    if collection.count() == 0 or not allowed_sensitivities:
        return []

    embedder = _get_embedder()
    query_embedding = embedder.embed_query(query)

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        where={"sensitivity": {"$in": allowed_sensitivities}},
        include=["documents", "metadatas", "distances"],
    )

    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    dists = results.get("distances", [[]])[0]

    citations: list[dict] = []
    for doc_text, meta, dist in zip(docs, metas, dists):
        # Convert cosine distance (0=identical) into intuitive similarity score (0..1)
        similarity = max(0.0, min(1.0, round(1.0 - float(dist), 3)))
        citations.append({
            "document_id": int(meta.get("document_id", 0)),
            "title": str(meta.get("title", "Untitled")),
            "category": str(meta.get("category", "General")),
            "sensitivity": str(meta.get("sensitivity", "Internal")),
            "chunk_index": int(meta.get("chunk_index", 0)),
            "score": similarity,
            "excerpt": doc_text[:400].strip(),
        })
    return citations


def _build_local_extractive_answer(question: str, citations: list[dict]) -> str:
    """Generate a concise, grounded extractive answer without an external LLM."""
    if not citations:
        return (
            "I could not find any matching documents within your access permissions "
            "to answer this question."
        )

    query_terms = set(re.findall(r"[a-z0-9]{3,}", question.lower()))
    scored_sentences: list[tuple[int, str, dict]] = []

    for c in citations:
        for sentence in re.split(r"(?<=[.!?])\s+", c["excerpt"].replace("\n", " ")):
            s = sentence.strip()
            if len(s) < 25:
                continue
            overlap = len(query_terms & set(re.findall(r"[a-z0-9]{3,}", s.lower())))
            scored_sentences.append((overlap, s, c))

    scored_sentences.sort(key=lambda item: item[0], reverse=True)
    selected = scored_sentences[:3] if scored_sentences else []

    if not selected:
        top = citations[0]
        return (
            f"Based on [{top['title']} (Chunk {top['chunk_index']})]: "
            f"{top['excerpt'][:260]}"
        )

    lines = ["Based on the documents you are authorized to access (local extractive mode):"]
    for _, sentence, meta in selected:
        lines.append(f"- {sentence} [{meta['title']}, Chunk {meta['chunk_index']}]")
    return "\n".join(lines)


def answer_question(
    question: str,
    allowed_sensitivities: list[str],
    top_k: int = 4,
) -> dict:
    """Run RBAC-filtered RAG Q&A and return answer, mode, and citations."""
    citations = semantic_search(question, allowed_sensitivities, top_k=top_k)

    if settings.llm_enabled and citations:
        try:
            from langchain_core.messages import HumanMessage, SystemMessage
            from langchain_openai import ChatOpenAI

            context_block = "\n\n".join(
                f"[{c['title']} | Chunk {c['chunk_index']} | {c['sensitivity']}]\n{c['excerpt']}"
                for c in citations
            )
            llm = ChatOpenAI(
                api_key=settings.OPENAI_API_KEY,
                model=settings.OPENAI_MODEL,
                temperature=0.2,
            )
            response = llm.invoke([
                SystemMessage(
                    content=(
                        "You are AuditLens AI, an enterprise compliance assistant. "
                        "Answer concisely using ONLY the provided context. "
                        "Cite sources inline as [Document Title, Chunk N]. "
                        "If the context lacks the answer, say so clearly."
                    )
                ),
                HumanMessage(
                    content=f"Context:\n{context_block}\n\nQuestion: {question}"
                ),
            ])
            return {
                "question": question,
                "answer": str(response.content),
                "mode": "openai",
                "citations": citations,
            }
        except Exception:
            # Gracefully fall back if API key is invalid or unreachable
            pass

    return {
        "question": question,
        "answer": _build_local_extractive_answer(question, citations),
        "mode": "local_fallback",
        "citations": citations,
    }
