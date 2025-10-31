from collections.abc import Callable
from typing import Dict, List

from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient
from sailib.embedding.vectordb import VectorDB

PreEmbedding = Callable[[List[dict]], List[str]]

def _pre_embedding_(tools: None|List[dict]=None) -> list[str]:
    return [tool['description'] for tool in tools]

class MCPFilter(MultiServerMCPClient):
    def __init__(self, connections: Dict[str, Dict[str, str]], gentexts: PreEmbedding = None):
        super().__init__(connections)
        self.vdb = VectorDB(collection="mcp_tools")
        self.gentexts = gentexts or _pre_embedding_
        self.tools: Dict[str, Dict[str, BaseTool]] = {}

    async def __get_tools(self, server_name: str):
        if server_name in self.tools:
            return

        _tools = await super().get_tools(server_name=server_name)
        self.tools[server_name] = {}
        ids = []
        metadatas = []
        for _tool in _tools:
            ids.append(f"{server_name}.{_tool.name}")
            metadatas.append({
                "server": server_name,
                "name": _tool.name,
                "description": _tool.description
            })
            self.tools[server_name].update({ _tool.name: _tool })
        texts = self.gentexts(metadatas)
        self.vdb.add(ids=ids, texts=texts, metadatas=metadatas)

    async def get_tools(
        self,
        server_name: str | None = None,
        query: str | None = None,
        top_k: int = 5,
    ) -> List[BaseTool]:
        _servers = [server_name] if server_name else self.connections.keys()
        for _server in _servers:
            await self.__get_tools(server_name=_server)

        where = {"server": {"$in": _servers}} if server_name else None
        results = self.vdb.get(query, where=where, n=top_k)
        filtered_tools = []
        for meta in results.get("metadatas", [])[0]:
            filtered_tools.append(self.tools[meta['server']][meta['name']])
        return filtered_tools