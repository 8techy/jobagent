# API + worker image (the worker runs the same package with a celery command; DECISIONS D1).
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN useradd --create-home --uid 10001 app
WORKDIR /srv/api

COPY pyproject.toml ./
RUN mkdir app && touch app/__init__.py && pip install ".[sentry]" && rm -rf app build *.egg-info

COPY . .
RUN pip install --no-deps . && chown -R app:app /srv/api
USER app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
