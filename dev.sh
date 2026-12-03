#!/usr/bin/env bash
# Start the whole app for local development in one go.
#   ./dev.sh
# Backend: http://127.0.0.1:8000 (log in /tmp/backend.log)
# Frontend: http://localhost:5173
set -e
cd "$(dirname "$0")"

echo "1/4  Stopping old servers"
pkill -f "uvicorn app.main:app" 2>/dev/null || true
pkill -f "vite" 2>/dev/null || true
sleep 1

echo "2/4  Installing dependencies (fast if already installed)"
(cd backend && pip install -q -r requirements.txt)
(cd frontend && npm install --silent)

echo "3/4  Starting database + backend"
if grep -q postgresql backend/.env 2>/dev/null; then
  docker compose up -d --wait db >/dev/null 2>&1 || { docker compose down >/dev/null 2>&1; docker compose up -d --wait db >/dev/null; }
fi
(cd backend && alembic upgrade head >/dev/null && \
  nohup uvicorn app.main:app --host 127.0.0.1 --port 8000 > /tmp/backend.log 2>&1 &)
for i in $(seq 1 20); do
  if curl -sf http://127.0.0.1:8000/health >/dev/null; then echo "     backend OK"; break; fi
  sleep 1
  if [ "$i" = 20 ]; then echo "     backend did not start, see /tmp/backend.log"; tail -20 /tmp/backend.log; exit 1; fi
done

echo "4/4  Starting frontend (Ctrl+C to stop)"
cd frontend && npm run dev
