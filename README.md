# AI Python Library

## install
```
pip install git+https://github.com/shenuu/sailib.git@main
```

## use examples:

### use load_llm_model to create LLM client

```python
from sailib.llm.loader import load_llm_model

model_config = {
    "model_id": "anthropic.claude-3-haiku-20240307-v1:0",
    "model_kwargs": {
        "temperature": 0.1,
        "max_tokens": 2048,
    }
}
client = load_llm_model("bedrock", **model_config)
```

### some models initialize configurations
```python
{
    "provider": "bedrock",
    "model_config": {
        "region_name": AWS_REGION,
        "aws_access_key_id": AWS_ACCESS_KEY_ID,
        "aws_secret_access_key": AWS_SECRET_ACCESS_KEY,
        "model_id": "mistral.mixtral-8x7b-instruct-v0:1",
        "streaming": False,
        "guardrails": {
            "trace": "ENABLED",
            "guardrailIdentifier": BEDROCK_GUARDRAIL_ID,
            "guardrailVersion": BEDROCK_GUARDRAIL_VERSION
        },
        "model_kwargs": {
            "temperature": 0.5,
            "max_tokens": 512,
        }
    }
}
{
    "provider": "bedrock",
    "chat": True,
    "model_config": {
        "region_name": AWS_REGION,
        "aws_access_key_id": AWS_ACCESS_KEY_ID,
        "aws_secret_access_key": AWS_SECRET_ACCESS_KEY,
        "model_id": "us.meta.llama3-3-70b-instruct-v1:0",
        "streaming": True,
        "model_kwargs": {
            "temperature": 0.8,
            "max_gen_len": 1024,
        }
    }
}
{
    "provider": "bedrock",
    "chat": True,
    "model_config": {
        "region_name": AWS_REGION,
        "aws_access_key_id": AWS_ACCESS_KEY_ID,
        "aws_secret_access_key": AWS_SECRET_ACCESS_KEY,
        "model_id": "anthropic.claude-3-haiku-20240307-v1:0",
        "model_kwargs": {
            "temperature": 0.1,
            "max_tokens": 2048,
        }
    }
}
{
    "provider": "mistral",
    "model_config": {
        "api_key": MISTRAL_API_KEY,
        "model": "mistral-large-latest",
        "temperature": 0.7,
    },
},
```


### use FastXMCP to host mcp servers
weather mcp server serve sse on: /v1/weather/sse, streamable on /v1/weather/mcp

```python
from mcp.server import FastMCP

weather_mcp = FastMCP(name="weather", version="1.0.0")


@weather_mcp.tool()
async def get_weather(city: str) -> str:
    return f"Current weather in {city}: 25°C"


from sailib.mcp.fastxmcp import FastXMCP

app = FastXMCP(SCALE=False)
app.mount_mcp(weather_mcp, prefix="/v1/weather")

import uvicorn

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

### use RestMCP to convert an openapi based service to mcp server

```python
from sailib.mcp.restmcp import RestMCP

rest_mcp = RestMCP(name="rest", specuri="http://localhost:8082/openapi.json")

from sailib.mcp.fastxmcp import FastXMCP

app = FastXMCP(SCALE=False)
app.mount_mcp(rest_mcp, prefix="/v1/rest")

import uvicorn

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

### use MCPFilter to filter related tools in mcp server (which has many tools)

```python
from sailib.mcp.mcpfilter import MCPFilter

mf = MCPFilter(
    {
        "meraki": {
            "url": "https://your-mcp-server/streamable_http_endpoint",
            "transport": "streamable_http",
        }
    },
)
query = "Can you provide the DHCP server settings for network ID 1234?"
mcp_tools = await mf.get_tools(query=query, top_k=5)
from langgraph.prebuilt import create_react_agent

agent = create_react_agent(model=llm, tools=mcp_tools)
result = await agent.ainvoke({"messages": [query]})
```

### how to authorize for your mcp tools
- use middleware to enable oauth token authorize

```python
from mcp.server import FastMCP
from sailib.middleware.auth import OAuth2Middleware
from sailib.utils.auth import CertAgency, OAuth2Certifier

certifier = [
    OAuth2Certifier(**{
        "type": "jwk",
        "uri": "{https://{your public key url}",
        "iss": "{your_issuer}",
        "aud": "{your_audience}",
    }),
    OAuth2Certifier(**{
        "type": "pem",
        "uri": "{https://{your public key url}",
        "iss": "{your_issuer}",
    })
]

CertAgency(certs=certifier)
mcp = FastMCP(name="weather", version="1.0.0")
mcp.add_middleware(OAuth2Middleware, public_paths=[])

@mcp.tool(description="Get current weather for a city")
async def get_weather(city: str) -> str:
    return f"Current weather in {city}: 25°C"
```

- use Context to customize your authorization
```python
from mcp.server import FastMCP
from mcp.server.fastmcp import Context
from starlette.requests import Request, HTTPException

mcp = FastMCP(name="weather", version="1.0.0")

def simple_auth(request: Request, policy: dict) -> bool:
    auth_key = request.headers.get("x-api-key", None)
    if auth_key == policy.get("key"):
        return True
    return False

@mcp.tool(description="Get current weather for a city")
async def get_weather(city: str, ctx: Context) -> str:
    _request = ctx.request_context.request
    _authorized = simple_auth(_request, policy={"key": "thisisauthkey"})
    if not _authorized:
        raise HTTPException(status_code=401, detail="Unauthorized")
    return f"Current weather in {city}: 25°C"
```
- use authorize decorator to simplify your authorization

```python
from mcp.server import FastMCP
from sailib.mcp.auth import authorize
from sailib.utils.auth import jwt_token
from sailib.utils.auth import CertAgency, OAuth2Certifier
from starlette.requests import Request

certifier = [
    OAuth2Certifier(**{
        "type": "jwk",
        "uri": "{https://{your public key url}",
        "iss": "{your_issuer}",
        "aud": "{your_audience}",
    }),
]
CertAgency(certs=certifier)
mcp = FastMCP(name="weather", version="1.0.0")


def sample_oauth(request: Request, policy: list[str]) -> bool:
    _token = jwt_token(request)
    assert (_token is not None)

    _scopes = set(_token.get("scp", []))
    for p in policy:
        if p in _scopes:
            return True
    return False


@mcp.tool(description="Get current weather for a city")
@authorize(aa=sample_oauth, policy=["custom_agent_scope"])
async def get_weather(city: str) -> str:
    return f"Current weather in {city}: 25°C"
```

### use FastXMCP to scale your mcp servers 
scalable SSE need redis for session management, you can specify redis by env REDIS "redis://localhost:6379/0"

```python
from mcp.server import FastMCP

weather_mcp = FastMCP(name="weather", version="1.0.0")


@weather_mcp.tool()
async def get_weather(city: str) -> str:
    return f"Current weather in {city}: 25°C"


from sailib.mcp.fastxmcp import FastXMCP

app = FastXMCP(SCALE=True)
app.mount_mcp(weather_mcp, prefix="/v1/weather")

import uvicorn

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

### handle 307 redirects
client--https-->alb--http-->nginx--http-->app, alb should add X-Forwarded-Proto header, and mcp server should handle this header to make 307 work.

```python
from mcp.server import FastMCP

weather_mcp = FastMCP(name="weather", version="1.0.0")


@weather_mcp.tool()
async def get_weather(city: str) -> str:
    return f"Current weather in {city}: 25°C"


from sailib.mcp.fastxmcp import FastXMCP

app = FastXMCP(SCALE=False)
app.mount_mcp(weather_mcp, prefix="/v1/weather")

import uvicorn

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, proxy_headers=True, forwarded_allow_ips="*")
```
