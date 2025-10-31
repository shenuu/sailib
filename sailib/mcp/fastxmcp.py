import os
from contextlib import asynccontextmanager, AsyncExitStack

from fastapi import FastAPI, Request
from mcp.server import FastMCP

from sailib.mcp.sse import SSE

import logging
logger = logging.getLogger(os.getenv("APP_NAME"))

class FastXMCP(FastAPI):
    def __init__(self, *args, scale=False, **kwargs):
        self.mcp_server :[FastMCP] = []
        self.scalable = scale
        super().__init__(lifespan=_lifespan_, *args, **kwargs)

    def mount_mcp(self, mcp: FastMCP, prefix: str = None):
        _prefix = (prefix or f"/{mcp.name}").lower()
        _sseep = f"{_prefix}/sse"
        _msgep = f"{_prefix}/messages"
        _stmep = f"{_prefix}/mcp"

        if self.scalable:
            self._scalable_mcp(mcp, _sseep, _msgep, _stmep)
        else:
            #self._un_scalable_mcp(mcp, _sseep, _msgep, _stmep)
            self._un_scalable_mcp_(mcp, _prefix)

        self.mcp_server.append(mcp)

    def _scalable_mcp(self, mcp: FastMCP, sse_ep: str, msg_ep: str, stm_ep: str):
        # add sse message post endpoint
        self.add_api_route(msg_ep, SSE.messages, methods=["POST"])

        # add sse event deliver endpoint
        @self.get(sse_ep)
        async def sse_routing(request: Request):
            sse = SSE(mcp._mcp_server, msg_ep)
            await sse.sse_connect(request)
            logger.debug(f"sse_routing exit...")

        # add streamable endpoint, only support stateless for scaling
        mcp.settings.streamable_http_path = "/"
        mcp.settings.stateless_http = True
        self.mount(stm_ep, mcp.streamable_http_app())

    # Mount MCP with optional prefix, do not support scale
    def _un_scalable_mcp(self, mcp: FastMCP, sse_ep: str, msg_ep: str, stm_ep: str):
        # sse event serve on sse_ep
        # sse message serve on f"{sse_ep}/messages"
        # streamable http serve on stm_ep
        # add sse endpoint
        mcp.settings.sse_path = "/"
        self.mount(sse_ep, mcp.sse_app())
        # add streamable endpoint
        mcp.settings.streamable_http_path = "/"
        self.mount(stm_ep, mcp.streamable_http_app())

    # Mount MCP with optional prefix, do not support scale
    def _un_scalable_mcp_(self, mcp: FastMCP, prefix: str):
        # add sse endpoint, and attach streamable routes in sse app
        # sse event serve on f"{prefix}/sse"
        # sse message serve on f"{prefix}/messages"
        # streamable http serve on f"{prefix}/mcp"
        _sse = mcp.sse_app()
        _stream = mcp.streamable_http_app()
        _sse.routes.extend(_stream.routes)
        self.mount(prefix, _sse)

@asynccontextmanager
async def _lifespan_(app: FastXMCP):
    async with AsyncExitStack() as stack:
        for _mcp in app.mcp_server:
            logger.debug(f"MCP {_mcp.name} session manager starting...")
            await stack.enter_async_context(_mcp.session_manager.run())
        yield  # Application runs here
    logger.debug("Lifespan context manager shutdown...")
