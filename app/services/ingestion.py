import logging
from app.services.transcript import fetch_transcript, chunk_transcript
from app.services.vector_store import store_chunks
from app.services.video_state import set_status

logger = logging.getLogger(__name__)


def run_ingestion(video_id: str) -> None:
    try:
        set_status(video_id, "PROCESSING")
        snippets = fetch_transcript(video_id)
        chunks = chunk_transcript(snippets)
        stored = store_chunks(video_id, chunks)
        set_status(video_id, "COMPLETED", chunks=stored)
    except Exception:
        logger.exception("Ingestion failed for %s", video_id)
        set_status(
            video_id,
            "FAILED",
            error="Could not fetch a transcript (no captions, or YouTube blocked the request)",
        )