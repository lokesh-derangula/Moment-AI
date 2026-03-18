"""
Local in-memory vector store using FAISS.
No Docker or external services required.
Data is stored in memory for the session (persisted to disk on exit).
"""
import faiss  # type: ignore
import numpy as np  # type: ignore
import json
import os
from typing import Any, Dict, List, Optional, Tuple

DIMENSION = 384
INDEX_FILE = "faiss_index.bin"
METADATA_FILE = "faiss_metadata.json"

# Global in-memory store
_index: Optional[faiss.IndexFlatIP] = None
_metadata: List[Dict[str, Any]] = []  # Parallel list to FAISS index: [{video_id, start_time, end_time, text, vector}]

def init_db() -> None:
    """Load index from disk or create a fresh one."""
    global _index, _metadata
    if os.path.exists(INDEX_FILE) and os.path.exists(METADATA_FILE):
        print("Loading existing FAISS index from disk...")
        _index = faiss.read_index(INDEX_FILE)
        with open(METADATA_FILE, "r") as f:
            _metadata = json.load(f)
        if _index is not None:
            print(f"Loaded {_index.ntotal} vectors from disk.")
    else:
        print("Creating new in-memory FAISS index...")
        # Inner Product index (works as cosine similarity when vectors are normalised)
        _index = faiss.IndexFlatIP(DIMENSION)
        _metadata = []
        print("FAISS index ready.")

def is_video_indexed(video_id: str) -> bool:
    """Return True if at least one chunk for this video_id is already stored."""
    return any(m["video_id"] == video_id for m in _metadata)


def _save() -> None:
    """Persist index + metadata to disk so data survives restarts."""
    if _index is not None:
        faiss.write_index(_index, INDEX_FILE)
    with open(METADATA_FILE, "w") as f:
        json.dump(_metadata, f)

def insert_chunk(video_id: str, start: float, end: float, text: str, vector: List[float]) -> bool:
    """Insert a single embedded chunk into FAISS (saves after insert)."""
    return len(insert_chunks_batch(video_id, [(start, end, text, vector)])) > 0

def insert_chunks_batch(video_id: str, chunks: List[Tuple[float, float, str, List[float]]]) -> List[Dict[str, Any]]:
    """
    Batch-insert many chunks at once and save only once at the end.
    chunks: list of (start, end, text, vector) tuples.
    Returns the list of inserted metadata entries.
    """
    global _index, _metadata
    local_index = _index
    if not chunks or local_index is None:
        return []

    vectors = np.array([c[3] for c in chunks], dtype=np.float32)  # shape (N, 384)
    faiss.normalize_L2(vectors)

    new_entries = []
    for i, (start, end, text, _) in enumerate(chunks):
        new_entries.append({
            "video_id": video_id,
            "start_time": start,
            "end_time": end,
            "text": text,
            "vector": vectors[i].tolist()  # already normalised
        })

    if local_index is not None:
        local_index.add(vectors)
        _metadata.extend(new_entries)
        _save()  # persist once for all chunks
    
    return new_entries

def search_vectors(vector: List[float], limit: int = 5, video_filter: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return top-k results. Optionally filter by video_id."""
    global _index, _metadata
    local_index = _index
    if local_index is None or local_index.ntotal == 0:
        return []

    vec = np.array([vector], dtype=np.float32)
    faiss.normalize_L2(vec)

    results: List[Dict[str, Any]] = []

    if local_index is not None:
        # Search more than needed so we can filter
        k = min(int(local_index.ntotal), limit * 10 if video_filter else limit)
        
        from typing import cast
        # faiss returns tuple of numpy arrays, type hint manually to avoid Pyre Unknown errors
        res = cast(Tuple[Any, Any], local_index.search(vec, k))
        scores_arr = res[0]
        indices_arr = res[1]

        for score, idx in zip(scores_arr[0], indices_arr[0]):
            if idx == -1:
                continue
            meta = _metadata[int(idx)]
            if video_filter and meta["video_id"] != video_filter:
                continue
            results.append({
                "score": float(score),
                "payload": meta
            })
            if len(results) >= limit:
                break

    return results

def clear_video(video_id: str) -> None:
    """Remove all indexed chunks for a specific video (rebuild index from stored vectors)."""
    global _index, _metadata
    new_meta = [m for m in _metadata if m["video_id"] != video_id]
    _index = faiss.IndexFlatIP(DIMENSION)
    _metadata = new_meta
    if _metadata and _index is not None:
        # Re-insert surviving vectors (already normalised when first stored)
        vecs = np.array([m["vector"] for m in _metadata], dtype=np.float32)
        _index.add(vecs)
    _save()
