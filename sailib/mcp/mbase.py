from abc import ABC, abstractmethod

class MBroker(ABC):
    @abstractmethod
    async def new_session(self, session_id: str):
        pass

    @abstractmethod
    async def del_session(self, session_id: str):
        pass

    @abstractmethod
    async def get_session(self, session_id: str) -> bool:
        pass

    @abstractmethod
    async def put_message(self, session_id: str, message: str):
        pass

    @abstractmethod
    async def message_stream(self):
        pass

def new_broker(type: str, **kwargs) -> MBroker:
    if type == "redis":
        from sailib.mcp.mredis import MRedis
        return MRedis(**kwargs)
    else:
        return None