from app.services.redis_client import r

DONE_TTL = 60 * 60 * 24 * 7   # completed videos kept 7 days
IN_PROGRESS_TTL = 60 * 60     # a stuck job expires after 1 hour


def _key(video_id: str) -> str:
    return f"video:{video_id}"


def get_video(video_id: str) -> dict:
    return r.hgetall(_key(video_id))


def start_job(video_id: str) -> None:
    r.delete(_key(video_id))  # clear any old FAILED state and error
    set_status(video_id, "PENDING")


def set_status(video_id: str, status: str, **extra) -> None:
    r.hset(_key(video_id), mapping={"status": status, **extra})
    ttl = DONE_TTL if status == "COMPLETED" else IN_PROGRESS_TTL
    r.expire(_key(video_id), ttl)