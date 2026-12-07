import os
import redis

from datetime import datetime, timezone

LUA_SCRIPT = """
local count = tonumber(redis.call('GET', KEYS[1]) or '0')
local limit = tonumber(ARGV[1])
local suspicious = tonumber(ARGV[2])

if suspicious == 1 and count < limit then
    count = redis.call('INCR', KEYS[1])
    if count == 1 then
        redis.call('EXPIRE', KEYS[1], 172800)
    end
    return {1, count}
end

return {0, count}
"""

class AlertBudget:

    def __init__(self, limit, prefix="fraudguard:alerts"):

        self.limit = int(limit)
        self.prefix = prefix

        self.client = redis.Redis.from_url(
            os.getenv(
                "REDIS_URL",
                "redis://127.0.0.1:6379/0"
            ),
            decode_responses=True,
            socket_connect_timeout=0.5,
            socket_timeout=0.5
        )

        self.script = self.client.register_script(
            LUA_SCRIPT
        )

    def current_key(self):

        today = datetime.now(timezone.utc).strftime(
            "%Y-%m-%d"
        )

        return f"{self.prefix}:{today}"

    def reserve(self, suspicious):

        created, count = self.script(
            keys=[self.current_key()],
            args=[
                self.limit,
                int(suspicious)
            ]
        )

        return bool(created), int(count)

    def status(self):

        count = int(
            self.client.get(self.current_key()) or 0
        )

        return {
            "daily_budget": self.limit,
            "alerts_today": count,
            "remaining_alerts": max(
                0, self.limit - count
            )
        }
