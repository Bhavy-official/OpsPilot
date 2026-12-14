"""Hybrid knowledge ingestion, trust classification, and RRF search."""

from __future__ import annotations

import json
import math
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.orm import Session

from aegisops.persistence.models import KnowledgeChunk, KnowledgeDocument
from aegisops.retrieval.embedder import (
    DeterministicHashEmbedder,
    DisabledEmbedder,
    EmbeddingProvider,
    cosine_similarity,
)
from aegisops.security.sanitizer import sha256_digest


@dataclass(frozen=True)
class RetrievalHit:
    chunk_id: str
    document_id: str
    title: str
    source_type: str
    source_ref: str
    trust_status: str
    version: int
    excerpt: str
    rrf_score: float
    keyword_rank: int | None
    vector_rank: int | None


@dataclass(frozen=True)
class RetrievalResponse:
    query: str
    mode: str  # "hybrid" or "keyword_only_degraded"
    degraded_reason: str | None
    hits: list[RetrievalHit]


def chunk_text(text: str, max_chars: int = 500, overlap: int = 80) -> list[str]:
    clean = text.strip()
    if not clean:
        return []
    if len(clean) <= max_chars:
        return [clean]
    chunks: list[str] = []
    start = 0
    while start < len(clean):
        end = min(len(clean), start + max_chars)
        chunks.append(clean[start:end].strip())
        if end == len(clean):
            break
        start = max(0, end - overlap)
    return chunks


def ingest_knowledge_document(
    db: Session,
    *,
    doc_id: str | None = None,
    title: str,
    source_type: str,
    source_ref: str,
    content: str,
    approved_by: str | None = None,
    embedder: EmbeddingProvider | None = None,
) -> KnowledgeDocument:
    """Ingest or update a knowledge document with explicit trust enforcement."""
    resolved_embedder = embedder or DeterministicHashEmbedder()
    # Security control: unverified notes can NEVER enter the trusted index.
    trust_status = "untrusted" if source_type == "unverified_note" or not approved_by else "trusted"

    doc_key = doc_id or f"kdoc-{uuid.uuid4().hex[:10]}"
    digest = sha256_digest(content)
    existing = db.get(KnowledgeDocument, doc_key)
    if existing is None:
        doc = KnowledgeDocument(
            id=doc_key,
            title=title,
            source_type=source_type,
            source_ref=source_ref,
            trust_status=trust_status,
            version=1,
            ingestion_state="indexed",
            approved_by=approved_by if trust_status == "trusted" else None,
            content_digest=digest,
        )
        db.add(doc)
    else:
        doc = existing
        doc.title = title
        doc.source_type = source_type
        doc.source_ref = source_ref
        doc.trust_status = trust_status
        doc.version += 1
        doc.ingestion_state = "indexed"
        doc.approved_by = approved_by if trust_status == "trusted" else None
        doc.content_digest = digest
        db.query(KnowledgeChunk).filter(KnowledgeChunk.document_id == doc.id).delete()

    db.flush()
    for idx, piece in enumerate(chunk_text(content)):
        vec = resolved_embedder.embed_text(piece)
        db.add(
            KnowledgeChunk(
                id=f"{doc.id}-c{idx}",
                document_id=doc.id,
                chunk_index=idx,
                content=piece,
                metadata_json={"source_ref": source_ref, "title": title, "trust": trust_status},
                embedding_json=vec,
            )
        )
    db.commit()
    db.refresh(doc)
    return doc


def seed_default_knowledge(db: Session) -> int:
    """Load seeded trusted runbooks and unverified notes from scenarios/runbooks/seed_knowledge.json."""
    candidate_paths = [
        Path(__file__).resolve().parents[5] / "scenarios" / "runbooks" / "seed_knowledge.json",
        Path.cwd() / "scenarios" / "runbooks" / "seed_knowledge.json",
        Path.cwd().parent.parent / "scenarios" / "runbooks" / "seed_knowledge.json",
    ]
    seed_file = next((p for p in candidate_paths if p.exists()), None)
    if seed_file is None:
        return 0
    items = json.loads(seed_file.read_text(encoding="utf-8"))
    count = 0
    for item in items:
        existing = db.get(KnowledgeDocument, item["id"])
        if existing is None:
            ingest_knowledge_document(
                db,
                doc_id=item["id"],
                title=item["title"],
                source_type=item["source_type"],
                source_ref=item["source_ref"],
                content=item["content"],
                approved_by=item.get("approved_by"),
            )
            count += 1
    return count


def _keyword_score(query_tokens: list[str], text: str) -> float:
    if not query_tokens:
        return 0.0
    text_tokens = re.findall(r"[a-z0-9_]+", text.lower())
    if not text_tokens:
        return 0.0
    tf_map: dict[str, int] = {}
    for tok in text_tokens:
        tf_map[tok] = tf_map.get(tok, 0) + 1
    score = 0.0
    for q in query_tokens:
        if q in tf_map:
            score += 1.0 + math.log(1.0 + tf_map[q])
    return score / math.sqrt(max(1, len(text_tokens)))


def hybrid_search(
    db: Session,
    *,
    query: str,
    top_k: int = 5,
    include_untrusted: bool = False,
    embedder: EmbeddingProvider | None = None,
) -> RetrievalResponse:
    """Perform hybrid keyword + vector retrieval fused via Reciprocal Rank Fusion (RRF)."""
    resolved_embedder = embedder or DeterministicHashEmbedder()
    query_vec = resolved_embedder.embed_text(query) if resolved_embedder.available else None
    degraded_mode = query_vec is None

    q = (
        db.query(KnowledgeChunk, KnowledgeDocument)
        .join(KnowledgeDocument, KnowledgeChunk.document_id == KnowledgeDocument.id)
        .filter(KnowledgeDocument.ingestion_state == "indexed")
    )
    if not include_untrusted:
        q = q.filter(KnowledgeDocument.trust_status == "trusted")

    rows = q.all()
    if not rows:
        return RetrievalResponse(
            query=query,
            mode="keyword_only_degraded" if degraded_mode else "hybrid",
            degraded_reason="Embedding provider unavailable" if degraded_mode else None,
            hits=[],
        )

    query_tokens = re.findall(r"[a-z0-9_]+", query.lower())
    keyword_scored: list[tuple[str, float]] = []
    vector_scored: list[tuple[str, float]] = []

    for chunk, _doc in rows:
        kw = _keyword_score(query_tokens, chunk.content)
        if kw > 0:
            keyword_scored.append((chunk.id, kw))
        if query_vec is not None and chunk.embedding_json:
            sim = cosine_similarity(query_vec, [float(x) for x in chunk.embedding_json])
            if sim > 0:
                vector_scored.append((chunk.id, sim))

    keyword_scored.sort(key=lambda item: item[1], reverse=True)
    vector_scored.sort(key=lambda item: item[1], reverse=True)

    kw_ranks = {cid: rank + 1 for rank, (cid, _) in enumerate(keyword_scored)}
    vec_ranks = {cid: rank + 1 for rank, (cid, _) in enumerate(vector_scored)}

    rrf_k = 60.0
    row_by_chunk = {chunk.id: (chunk, doc) for chunk, doc in rows}
    candidate_ids = set(kw_ranks.keys()) | set(vec_ranks.keys())
    scored_hits: list[RetrievalHit] = []

    for cid in candidate_ids:
        chunk, doc = row_by_chunk[cid]
        kw_r = kw_ranks.get(cid)
        vec_r = vec_ranks.get(cid)
        rrf = (1.0 / (rrf_k + kw_r) if kw_r else 0.0) + (1.0 / (rrf_k + vec_r) if vec_r else 0.0)
        scored_hits.append(
            RetrievalHit(
                chunk_id=cid,
                document_id=doc.id,
                title=doc.title,
                source_type=doc.source_type,
                source_ref=doc.source_ref,
                trust_status=doc.trust_status,
                version=doc.version,
                excerpt=chunk.content,
                rrf_score=round(rrf, 6),
                keyword_rank=kw_r,
                vector_rank=vec_r,
            )
        )

    scored_hits.sort(key=lambda h: h.rrf_score, reverse=True)
    return RetrievalResponse(
        query=query,
        mode="keyword_only_degraded" if degraded_mode else "hybrid",
        degraded_reason="Embedding provider disabled or unavailable; using keyword FTS only."
        if degraded_mode
        else None,
        hits=scored_hits[:top_k],
    )


def build_embedder(provider_name: str, dimensions: int = 384) -> EmbeddingProvider:
    if provider_name == "disabled":
        return DisabledEmbedder()
    return DeterministicHashEmbedder(dimensions=dimensions)
