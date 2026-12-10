import logging
import os
import uvicorn
from fastapi import FastAPI, Request, Depends
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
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
from torrent_api._core.runtime import Runtime, set_default
from torrent_api.settings import Settings
from torrent_api._core.registry import DeprecatedSite
from contextlib import asynccontextmanager
from mangum import Mangum
from math import ceil
import time

startTime = time.time()
logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)


@asynccontextmanager
async def lifespan(app):
    runtime = Runtime(Settings.from_env())
    set_default(runtime)
    yield
    set_default(None)
    await runtime.aclose()


app = FastAPI(
    lifespan=lifespan,
    title="Torrent-Api-Py",
    version="1.0.1",
    description="Unofficial Torrent-Api",
    docs_url="/docs",
    contact={
        "name": "Neeraj Kumar",
        "url": "https://github.com/ryuk-me",
        "email": "neerajkr1210@gmail.com",
    },
)

origins = ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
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
            "version": "v" + "1.0.1",
            "ip": req.client.host,
            "uptime": ceil(getUptime(startTime)),
        }
    )


@app.exception_handler(DeprecatedSite)
async def deprecated_site(req: Request, exc: DeprecatedSite):
    return JSONResponse(
        status_code=410,
        content={"error": f"{exc.site} is deprecated: {exc.reason}"},
    )


app.include_router(search_router, prefix="/api/v1/search", dependencies=[Depends(authenticate_request)])
app.include_router(trending_router, prefix="/api/v1/trending", dependencies=[Depends(authenticate_request)])
app.include_router(category_router, prefix="/api/v1/category", dependencies=[Depends(authenticate_request)])
app.include_router(recent_router, prefix="/api/v1/recent", dependencies=[Depends(authenticate_request)])
app.include_router(combo_router, prefix="/api/v1/all", dependencies=[Depends(authenticate_request)])
app.include_router(site_list_router, prefix="/api/v1/sites", dependencies=[Depends(authenticate_request)])
app.include_router(search_url_router, prefix="/api/v1/search_url", dependencies=[Depends(authenticate_request)])
app.include_router(home_router, prefix="")

handler = Mangum(app)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8009)
