import logging
import os
import time
from contextlib import asynccontextmanager
from math import ceil

from fastapi import FastAPI, Request, Depends
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from mangum import Mangum

import torrent_api
from torrent_api.client import AsyncClient
from torrent_api.settings import Settings
from torrent_api.server.routers.v1.search_router import router as search_router
from torrent_api.server.routers.v1.trending_router import router as trending_router
from torrent_api.server.routers.v1.catergory_router import router as category_router
from torrent_api.server.routers.v1.recent_router import router as recent_router
from torrent_api.server.routers.v1.combo_routers import router as combo_router
from torrent_api.server.routers.v1.sites_list_router import router as site_list_router
from torrent_api.server.routers.home import router as home_router
from torrent_api.server.routers.v1.search_url_router import router as search_url_router
from torrent_api.server.uptime import getUptime
from torrent_api.server.auth import authenticate_request
from torrent_api.server.errors import add_error_handlers


def create_app(settings: Settings | None = None) -> FastAPI:
    """The HTTP API. Without settings, its lifespan reads them from the environment (Settings.from_env())."""
    start_time = time.time()

    @asynccontextmanager
    async def lifespan(app):
        # read here, not at import, so importing the app touches no environment
        logging.basicConfig(
            level=os.environ.get("LOG_LEVEL", "INFO").upper(),
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        )
        app.state.client = AsyncClient(settings or Settings.from_env())
        try:
            yield
        finally:
            await app.state.client.close()

    app = FastAPI(
        lifespan=lifespan,
        title="Torrent-Api-Py",
        version=torrent_api.__version__,
        description="Unofficial Torrent-Api",
        docs_url="/docs",
        contact={
            "name": "Neeraj Kumar",
            "url": "https://github.com/ryuk-me",
            "email": "neerajkr1210@gmail.com",
        },
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    async def health_route(req: Request):
        """
        Health Route : Returns App details.

        """
        return JSONResponse(
            {
                "app": "Torrent-Api-Py",
                "version": "v" + torrent_api.__version__,
                "ip": req.client.host,
                "uptime": ceil(getUptime(start_time)),
            }
        )

    add_error_handlers(app)

    auth = [Depends(authenticate_request)]
    app.include_router(search_router, prefix="/api/v1/search", dependencies=auth)
    app.include_router(trending_router, prefix="/api/v1/trending", dependencies=auth)
    app.include_router(category_router, prefix="/api/v1/category", dependencies=auth)
    app.include_router(recent_router, prefix="/api/v1/recent", dependencies=auth)
    app.include_router(combo_router, prefix="/api/v1/all", dependencies=auth)
    app.include_router(site_list_router, prefix="/api/v1/sites", dependencies=auth)
    app.include_router(search_url_router, prefix="/api/v1/search_url", dependencies=auth)
    app.include_router(home_router, prefix="")
    return app


app = create_app()
handler = Mangum(app)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8009)
