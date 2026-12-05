import logging                    #-- Python library to log(record) events such as errors, warnings, and debug messages.

from fastapi import HTTPException, Request, Response

from app.services.rate_limiter import check_rate_limit

logger = logging.getLogger(__name__)


def rate_limit(name: str, limit: int, window_seconds: int):
    """Builds a dependency with its own limit for each route."""

    def dependency(request: Request, response: Response) -> None:
        client_ip = request.client.host if request.client else "unknown"

        try:
            allowed, remaining, retry_after = check_rate_limit(
                f"{name}:{client_ip}", limit, window_seconds
            )
        except Exception:
            # Redis is down. We "fail open" so the app keeps working.
            logger.exception("Rate limiter unavailable, allowing request")
            return

        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)

        if not allowed:
            raise HTTPException(
                status_code=429,
                detail=f"Too many requests. Try again in {retry_after} seconds.",
                headers={"Retry-After": str(retry_after)},
            )

    return dependency