"""Request dependencies: the API-key check and the app's AsyncClient."""
import os
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Security, status
from fastapi.security import APIKeyHeader

from torrent_api.client import AsyncClient

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def authenticate_request(
    x_api_key: str = Security(api_key_header),
):
    """
    Dependency function to authenticate a request with an API key.
    """
    api_key = os.environ.get("PYTORRENT_API_KEY")  # read per request, so the key can change without a restart
    if api_key and x_api_key != api_key:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: Incorrect credentials."
        )


def get_client(request: Request) -> AsyncClient:
    """The AsyncClient the app's lifespan built. Without it, fail rather than run with default settings."""
    client = getattr(request.app.state, "client", None)
    if client is None:
        # unhandled, so the server logs it with a traceback (even with logging unconfigured) and answers 500
        raise RuntimeError("No client: the app's lifespan didn't run (TestClient without `with`, or --lifespan off?)")
    return client


Client = Annotated[AsyncClient, Depends(get_client)]
