from starlette.applications import Starlette
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from sailib.utils.auth import jwt_token

class OAuth2Middleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app: Starlette,
        public_paths: list[str] = None,
    ):
        super().__init__(app)
        self.public_paths = set(public_paths or [])

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path in self.public_paths:
            return await call_next(request)

        _token = jwt_token(request)
        if _token:
            return await call_next(request)
        else:
            return JSONResponse(
                {"detail": "Unauthorized"},
                status_code=401,
            )