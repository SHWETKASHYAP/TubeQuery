from fastapi import FastAPI, HTTPException, BackgroundTasks, Response, Depends
from app.dependencies import rate_limit
from app.schemas import (
    IngestRequest, IngestResponse, StatusResponse,
    AskRequest, AskResponse, Source,
)
from app.services.transcript import (
    extract_video_id, make_timestamp_link, format_timestamp,
)
from app.services.vector_store import search_chunks
from app.services.llm import generate_answer
from app.services.video_state import get_video, start_job
from app.services.ingestion import run_ingestion

app = FastAPI(title="TubeQuery")

@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/v1/videos/ingest", response_model=IngestResponse, status_code=202,
    dependencies=[Depends(rate_limit("ingest", limit=5, window_seconds=3600))]
)
def ingest(req: IngestRequest, background_tasks: BackgroundTasks, response: Response):
    try:
        video_id = extract_video_id(req.url)
    except (ValueError, KeyError):
        raise HTTPException(status_code=400, detail="Not a valid YouTube video URL")

    status_url = f"/api/v1/videos/status/{video_id}"
    existing = get_video(video_id)
    status = existing.get("status")

    if status == "COMPLETED":
        response.status_code = 200  # nothing left to wait for
        return IngestResponse(
            video_id=video_id, status=status, status_url=status_url,
            chunks_stored=int(existing["chunks"]),
        )

    if status in ("PENDING", "PROCESSING"):
        return IngestResponse(video_id=video_id, status=status, status_url=status_url)

    # No job yet, or the last one FAILED: start a fresh one
    start_job(video_id)
    background_tasks.add_task(run_ingestion, video_id)
    return IngestResponse(video_id=video_id, status="PENDING", status_url=status_url)


@app.get("/api/v1/videos/status/{video_id}", response_model=StatusResponse)
def video_status(video_id: str):
    data = get_video(video_id)
    if not data:
        raise HTTPException(status_code=404, detail="Unknown video. Ingest it first.")
    return StatusResponse(
        video_id=video_id,
        status=data["status"],
        chunks=int(data["chunks"]) if "chunks" in data else None,
        error=data.get("error"),
    )

@app.post("/api/v1/videos/ask", response_model=AskResponse,
          dependencies=[Depends(rate_limit("ask", limit=2, window_seconds=60))]
)
def ask(req: AskRequest):
    chunks = search_chunks(req.video_id, req.question, k=4)
    if not chunks:
        status = get_video(req.video_id).get("status")
        if status in ("PENDING", "PROCESSING"):
            raise HTTPException(status_code=409, detail="Video is still being processed. Try again shortly.")
        raise HTTPException(status_code=404, detail="Video not ingested yet")

    answer = generate_answer(req.question, chunks)
    sources = [
        Source(
            timestamp=format_timestamp(c["start"]),
            url=make_timestamp_link(req.video_id, c["start"]),
            text=c["text"],
        )
        for c in chunks
    ]
    return AskResponse(answer=answer, sources=sources)