from pydantic import BaseModel


class IngestRequest(BaseModel):
    url: str


class IngestResponse(BaseModel):
    video_id: str
    status: str
    status_url: str
    chunks_stored: int | None = None

class StatusResponse(BaseModel):
    video_id: str
    status: str
    chunks: int | None = None
    error: str | None = None


class AskRequest(BaseModel):
    video_id: str
    question: str


class Source(BaseModel):
    timestamp: str   # "14:32"
    url: str         # clickable deep link
    text: str        # the chunk text used


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]