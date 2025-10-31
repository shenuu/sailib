import json
import os
from typing import List, Dict, Any, Union

import httpx

from mcp import types
from prance import ResolvingParser

from mcp.server import FastMCP

import logging
logger = logging.getLogger(os.getenv("APP_NAME"))

def _get_param_type(schema):
    if "anyOf" in schema:
        types = {schema.get("type") for schema in schema["anyOf"] if schema.get("type")}
        types.discard("null")
        return next(iter(types), "string")
    return schema.get("type", "string")

# Parse parameter from parameters
def _parameter_(name: str, param: dict) -> Dict[str, Dict[str, Any]]:
    _schema = param.get("schema", param)
    _param = {
        "name": name,
        "required": param.get("required", False),
        "description": _schema.get("description", None) or _schema.get("title", None),
        "type": _get_param_type(_schema)
    }
    return { name: _param }

# Parse parameters from requestBody schema
def _parameters_(schema: dict) -> Dict[str, Dict[str, Any]]:
    _params = {}
    _required = schema.get("required", [])
    for _name, _attr in schema.get("properties", {}).items():
        _param = _parameter_(_name, _attr)
        _param[_name]["required"] = _name in _required
        _params.update(_param)
    return _params

def _load_one_api(path, method, api):
    _id = api.get("operationId")
    _api = {
        "name": _id,
        "path": path,
        "method": method,
        "description": api.get("description", None) or api.get("summary", None) or f"{method.upper()} {_id}",
        "parameters": {"path": {}, "query": {}, "header":{}, "body": {}}
    }
    for _param in api.get("parameters", []):
        _in = _param.get("in")
        _name = _param.get("name")
        _api["parameters"][_in].update(_parameter_(_name, _param))

    _content = api.get("requestBody", {}).get("content", {})
    if _content:
        _schema = _content[next(iter(_content))].get("schema", {})
        _api["parameters"]["body"].update(_parameters_(_schema))
    return _id, _api

def _build_tool(api: Dict[str, Any]) -> types.Tool:
    _name = api.get("name")
    _desc = api.get("description")
    _props = {}
    for _k, _v in api.get("parameters", {}).items():
        _props.update(_v)
    input_schema = {
        "type": "object",
        "title": f"{api.get('name')} Arguments",
        "properties": _props,
    }
    return types.Tool(name=_name, description=_desc, inputSchema=input_schema)

async def _execute_api_tool(
    base_url: str,
    api: Dict[str, Any],
    args: Dict[str, Any]
) -> List[Union[types.TextContent, types.ImageContent, types.EmbeddedResource]]:
    _method = api.get("method")
    _path = api.get("path")
    _args = {k: args[k] for k in api.get("parameters", {}).get("path", {}).keys() if k in args}
    _api_url = base_url + _path.format(**_args)
    _query = {k: args[k] for k in api.get("parameters", {}).get("query", {}).keys() if k in args}
    _headers = {k: args[k] for k in api.get("parameters", {}).get("header", {}).keys() if k in args}
    _body = {k: args[k] for k in api.get("parameters", {}).get("body", {}).keys() if k in args}

    with httpx.Client() as client:
        res = client.request(
            url=_api_url,
            method=_method,
            params=_query,
            json=_body
        )
        try:
            result = res.json()
            text_result = json.dumps(result, indent=2, ensure_ascii=False)
        except json.JSONDecodeError:
            text_result = getattr(res, "text", str(res.content))

    return [types.TextContent(type="text", text=text_result)]

class RestMCP(FastMCP):
    def __init__(self, specuri: str, apibase: str=None, headers: dict=None, **kwargs):
        super().__init__(**kwargs)
        self._load_openapi(specuri, apibase, headers=headers)
        self._register_tools()

    def _load_openapi(self, specuri: str, apibase: str=None, headers: dict = None):
        parser = ResolvingParser(specuri)
        self.apibase = apibase or f"{parser.url.scheme}://{parser.url.netloc}"
        self.apis = {}
        for _path, _apis in parser.specification.get("paths", {}).items():
            for _method, _api in _apis.items():
                _id, _schema = _load_one_api(_path, _method, _api)
                self.apis.update({_id: _schema})

    def _register_tools(self):
        self.tools = [ _build_tool(api) for _, api in self.apis.items() ]

        @self._mcp_server.list_tools()
        async def list_tools() -> List[types.Tool]:
            return self.tools

        @self._mcp_server.call_tool()
        async def call_tool(
                name: str, args: Dict[str, Any]
        ) -> List[Union[types.TextContent, types.ImageContent, types.EmbeddedResource]]:
            return await _execute_api_tool(
                base_url=self.apibase,
                api=self.apis.get(name),
                args=args
            )