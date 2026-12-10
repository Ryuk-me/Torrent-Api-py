FROM python:3.13-slim
WORKDIR /app
# install into the image's Python; no separate venv needed in a container
ENV POETRY_VIRTUALENVS_CREATE=false PIP_NO_CACHE_DIR=1 WEB_CONCURRENCY=4
RUN pip install "poetry>=2,<3"
COPY pyproject.toml poetry.lock ./
# the redis extra lets the image use CACHE_BACKEND=redis; without REDIS_URL it uses sqlite
RUN poetry install --only main --no-root -E redis
COPY . .
# gunicorn reads the worker count from WEB_CONCURRENCY
CMD ["gunicorn", "-k", "uvicorn.workers.UvicornWorker", "--bind", "0.0.0.0:8009", "torrent_api.server.app:app"]
