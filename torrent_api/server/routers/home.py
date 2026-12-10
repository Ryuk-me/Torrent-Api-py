import os

from fastapi import APIRouter
from fastapi.responses import FileResponse, RedirectResponse


router = APIRouter(tags=["Home Route"])


@router.get("/")
async def home():
    # an installed server usually runs where there is no README.md
    return FileResponse("README.md") if os.path.isfile("README.md") else RedirectResponse("/docs")
