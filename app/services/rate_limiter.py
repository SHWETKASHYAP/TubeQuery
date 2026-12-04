import math
import time
import uuid

from app.services.redis_client import r

# Runs atomically inside Redis.
# KEYS[1] = the client's key, ARGV = now_ms, window_ms, limit, unique member
SLIDING_WINDOW_LUA = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]

-- 1. forget requests older than the window
redis.call('ZREMRANGEBYSCORE', key, 0, now - window)

-- 2. count what is left
local count = redis.call('ZCARD', key)

if count < limit then
  -- 3a. under the limit: record this request and allow it
  redis.call('ZADD', key, now, member)
  redis.call('PEXPIRE', key, window)
  return {1, limit - count - 1, 0}
else
  -- 3b. over the limit: reject, and work out when the oldest entry expires
  local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
  local retry_after = tonumber(oldest[2]) + window - now
  return {0, 0, retry_after}
end
"""

_script = r.register_script(SLIDING_WINDOW_LUA)


def check_rate_limit(identifier: str, limit: int, window_seconds: int):
    """Returns (allowed, remaining, retry_after_seconds)."""
    now_ms = int(time.time() * 1000)
    window_ms = window_seconds * 1000
    allowed, remaining, retry_after_ms = _script(
        keys=[f"ratelimit:{identifier}"],
        args=[now_ms, window_ms, limit, f"{now_ms}-{uuid.uuid4().hex}"],
    )
    return bool(allowed), int(remaining), max(1, math.ceil(retry_after_ms / 1000))