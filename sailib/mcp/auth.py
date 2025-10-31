import inspect
from typing import Any, get_type_hints
from functools import wraps
from mcp.server.fastmcp.server import Context

from starlette.requests import HTTPException

def _get_request(*args, **kwargs):
    _ctx = None
    for arg in args:
        if isinstance(arg, Context):
            _ctx = arg
            break
    if not _ctx:
        for key, value in kwargs.items():
            if isinstance(value, Context):
                _ctx = value
    try:
        if _ctx:
            return _ctx.request_context.request
    except Exception:
        return None

def _generate_internal_ctx_name(params: set[str], prefix) -> str:
    import random
    import string
    _choices = string.ascii_lowercase + string.digits
    while True:
        _suffix = ''.join(random.choices(_choices, k=4))
        _name = f"{prefix}{_suffix}"
        if _name not in params:
            return _name

def authorize(aa: callable, policy: Any=None):
    '''
    Authorization decorator for FastMCP tool functions.
    :param aa: Authentication/authorization callback function, function returns true if authorized.
    :param policy: policy to be passed to the authorization function.
    '''
    def decorator(func):
        _sig = inspect.signature(func)
        _hints = get_type_hints(func)
        _context = any(anno is Context for anno in _hints.values())
        _params = set(_sig.parameters.keys())
        _ctx = _generate_internal_ctx_name(_params, prefix="ctx_")

        @wraps(func)
        async def wrapper(*args, **kwargs):
            _request = _get_request(*args, **kwargs)
            if _request and aa(_request, policy):
                if not _context:
                    kwargs.pop(_ctx)
                return await func(*args, **kwargs)
            else:
                raise HTTPException(status_code=401, detail="Unauthorized")

        if not _context:
            _params = list(_sig.parameters.values()) + [
                inspect.Parameter(
                    name=_ctx,
                    kind=inspect.Parameter.KEYWORD_ONLY,
                    annotation=Context,
                )
            ]
            wrapper.__signature__ = _sig.replace(parameters=_params)
        return wrapper
    return decorator