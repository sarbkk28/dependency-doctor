# One image for the whole product: React UI built in stage 1, served by FastAPI.

# ---------- stage 1: build the frontend ----------
FROM node:22-alpine AS ui
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---------- stage 2: backend + built UI ----------
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

# Dependencies first so this layer is cached between code changes.
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
COPY --from=ui /ui/dist ./static

# Run as a non-root user: the app only reads uploads as text, but least privilege anyway.
RUN useradd --create-home appuser && chown -R appuser /app
USER appuser

EXPOSE 8000
# Hosting platforms pass the port in $PORT; default 8000 for docker compose.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
