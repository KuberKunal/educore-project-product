# Setup & Deployment Guide

## Stack Requirements

- Python 3.12+
- Node.js 20+
- PostgreSQL 16+
- Redis 7+
- S3-compatible object storage (MinIO / AWS S3 / Cloudflare R2)

## Local Development

### Backend

```bash
cd backend
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## Production Deployment (Docker Compose)

1. Copy `.env.example` to `.env` and replace all credentials (`JWT_SECRET_KEY`, `POSTGRES_PASSWORD`, `REDIS_PASSWORD`, `S3_*`, `PLATFORM_OWNER_*`).
2. Set `ENVIRONMENT=production`, `DEBUG=False`, and `COOKIE_SECURE=True` behind a TLS reverse proxy (Nginx/Caddy/Traefik).
3. Start the stack:

```bash
docker compose up --build -d
```

The backend entrypoint automatically runs `alembic upgrade head` before starting `uvicorn`.
