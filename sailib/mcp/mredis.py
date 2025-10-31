import os
from sailib.mcp.mbase import MBroker
#use async mode of redis
import redis.asyncio as redis
#from redis import Redis as redis

# Default Redis URL, format: redis://localhost:6379/0
# subscription doest not need db here
REDIS = os.getenv("REDIS", "redis://localhost:6379")

class MRedis(MBroker):
    def __init__(self, redis_url: str=REDIS):
        super().__init__()
        self.redis = redis.from_url(redis_url, encoding="utf-8", decode_responses=True)
        self.ps = None

    # NOTICE:
    # asynchronous subscription is not instantly visible
    # must read messages from the pubsub connection to confirm subscription
    async def new_session(self, session_id: str):
        self.ps = self.redis.pubsub()
        await self.ps.subscribe(session_id)

    async def del_session(self, session_id: str):
        await self.ps.unsubscribe(session_id)

    async def get_session(self, session_id: str) -> bool:
        numsub = await self.redis.execute_command('PUBSUB', 'NUMSUB', session_id)
        return numsub[1]>0

    async def put_message(self, session_id: str, message: str):
        await self.redis.publish(session_id, message)

    async def message_stream(self):
        while True:
            message = await self.ps.get_message(timeout=1)
            if not message:
                continue
            if message["type"] == "subscribe":
                pass
            elif message["type"]=="unsubscribe":
                break
            else:
                yield message["data"]
