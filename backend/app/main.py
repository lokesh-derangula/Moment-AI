from contextlib import asynccontextmanager
from typing import Optional
from pathlib import Path
from fastapi import FastAPI, HTTPException  # type: ignore
from fastapi.middleware.cors import CORSMiddleware  # type: ignore
from fastapi.staticfiles import StaticFiles  # type: ignore
from fastapi.responses import FileResponse  # type: ignore
from pydantic import BaseModel  # type: ignore
import app.services as services  # type: ignore
import app.database as db  # type: ignore

FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"

@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield

app = FastAPI(title="Video Moment Search Engine", lifespan=lifespan)

# Allow requests from the frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class IndexRequest(BaseModel):
    url: str

class SearchRequest(BaseModel):
    query: str
    video_id: Optional[str] = None

@app.post("/api/index_video")
async def index_video(req: IndexRequest):
    try:
        video_id = services.extract_video_id(req.url)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Fast-path: skip all work if this video is already in the index
    if db.is_video_indexed(video_id):
        print(f"Video {video_id} already indexed — returning cached result.")
        return {
            "status": "success",
            "message": "Video already indexed — search is ready!",
            "video_id": video_id
        }

    print(f"Fetching transcript for video {video_id}...")
    try:
        chunks = services.get_transcript_chunks(video_id, chunk_duration=30)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    if not chunks:
        return {"status": "success", "message": "No transcript found", "chunks_indexed": 0}

    print(f"Embedding and indexing {len(chunks)} chunks in batch...")
    # Embed all texts in one batched model inference — much faster than one-by-one
    texts = [chunk['text'] for chunk in chunks]
    vectors = services.embed_texts_batch(texts)

    # Build batch tuples and insert once (one FAISS add + one disk write)
    batch = [(chunk['start'], chunk['end'], chunk['text'], vector)
             for chunk, vector in zip(chunks, vectors)]
    inserted = db.insert_chunks_batch(video_id, batch)
    success_count = len(inserted)

    return {
        "status": "success",
        "message": f"Successfully indexed {success_count} chunks",
        "video_id": video_id
    }

@app.post("/api/search")
async def search_moments(req: SearchRequest):
    if not req.query:
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    print(f"Searching for: '{req.query}'")
    query_vector = services.embed_text(req.query)
    results = db.search_vectors(query_vector, limit=5, video_filter=req.video_id)

    formatted_results = []
    for hit in results:
        payload = hit.get('payload', {})
        vid_id = payload.get('video_id')
        start = payload.get('start_time', 0)
        youtube_url = f"https://www.youtube.com/watch?v={vid_id}&t={int(start)}s"

        formatted_results.append({
            "score": hit.get('score', 0),
            "video_id": vid_id,
            "start_time": start,
            "timestamp": f"{int(start // 60)}:{int(start % 60):02d}",
            "text": payload.get('text', ''),
            "url": youtube_url
        })

    return {"results": formatted_results}


# ── Serve frontend ──
@app.get("/")
async def serve_root():
    return FileResponse(FRONTEND_DIR / "index.html")

# Mount static frontend assets AFTER API routes so /api/* takes priority
app.mount("/", StaticFiles(directory=str(FRONTEND_DIR)), name="frontend")
