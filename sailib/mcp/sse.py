import os
import anyio
import asyncio
from typing import Any
from uuid import uuid4

from fastapi.requests import Request
from fastapi.responses import Response
from mcp.shared.message import SessionMessage
from sse_starlette import EventSourceResponse

from mcp.types import JSONRPCMessage
from sailib.mcp.mbase import new_broker

import logging
logger = logging.getLogger(os.getenv("APP_NAME"))

# server sent event class
class SSE():
    mhandler = new_broker("redis")
    def __init__(self, mcpserver, msgep="/messages/"):
        self.msgep = msgep
        self.mcp_server = mcpserver
        self.ehandler = new_broker("redis")
        self.session_id = uuid4().hex

    @classmethod
    async def messages(cls, session_id: str, message: JSONRPCMessage):
        if not await cls.mhandler.get_session(session_id):
            logger.warning(f"Could not find session for ID: {session_id}")
            return Response("Could not find session", status_code=404)
        await cls.mhandler.put_message(session_id, message.model_dump_json(by_alias=True, exclude_none=True))
        return Response("Accepted", status_code=202)

    async def sse_connect(self, request: Request):
        logger.debug(f"SSE connected, session_id={self.session_id}.")
        await self.ehandler.new_session(self.session_id)
        msg_stream_writer, msg_stream_reader = anyio.create_memory_object_stream[Any](0)
        mcp_stream_writer, mcp_stream_reader = anyio.create_memory_object_stream[Any](0)
        sse_stream_writer, sse_stream_reader = anyio.create_memory_object_stream[Any](0)

        # function reads message from mcp server and converts to json writes to response stream
        async def mcp_stream_pipe(rs, ws):
            session_uri = f"{self.msgep}?session_id={self.session_id}"
            await ws.send({"event": "endpoint", "data": session_uri})

            async for sm in rs:
                m = {"event": "message", "data": sm.message.model_dump_json(by_alias=True, exclude_none=True)}
                await ws.send(m)

        # function reads message from broker and writes to mcp server
        async def msg_stream_pipe(rs, ws):
            async for message in rs:
                m = JSONRPCMessage.model_validate_json(message)
                sm = SessionMessage(m)
                await ws.send(sm)

        # execute mcp server, handle message from message stream and generate mcp response
        async def mcp_server_runner(rs, ws):
            await self.mcp_server.run(rs, ws, self.mcp_server.create_initialization_options())

        async def data_routing_tasks():
            await asyncio.gather(
                msg_stream_pipe(self.ehandler.message_stream(), msg_stream_writer),
                mcp_server_runner(msg_stream_reader, mcp_stream_writer),
                mcp_stream_pipe(mcp_stream_reader, sse_stream_writer),
            )

        async def _cleanup_():
            logger.debug(f"SSE disconnected, session_id={self.session_id}")
            await self.ehandler.del_session(self.session_id)
            await msg_stream_writer.aclose()
            await msg_stream_reader.aclose()
            await mcp_stream_writer.aclose()
            await mcp_stream_reader.aclose()
            await sse_stream_writer.aclose()
            await sse_stream_reader.aclose()
            logger.debug(f"Cleanup completed for session_id={self.session_id}.")

        response = EventSourceResponse(content=sse_stream_reader, data_sender_callable=data_routing_tasks)
        try:
            await response.__call__(scope=request.scope, receive=request.receive, send=request._send)
        except Exception as e:
            logger.warning(f"SSE disconnected, session_id={self.session_id}. error={e}")
        finally:
            await _cleanup_()