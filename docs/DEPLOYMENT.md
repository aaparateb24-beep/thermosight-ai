# Deployment Guide

## Docker Compose (Recommended Production-Style Stack)
1. Copy `.env.example` to `.env` and set strong values for `SECRET_KEY`, `POSTGRES_PASSWORD`, and optional `LLM_PROVIDER`/`LLM_API_KEY`.
2. Start services:
   ```bash
   docker compose up --build -d
   ```
3. Verify:
   - Frontend: `http://localhost:3000`
   - Backend API health: `http://localhost:8000/api/health`
   - OpenAPI docs: `http://localhost:8000/docs`

## Environment Variables
| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | SQLAlchemy DB URL | `sqlite:///./storage/thermosight.db` |
| `SECRET_KEY` | JWT signing key (use 32+ random bytes in prod) | Auto-generated per boot in dev |
| `CORS_ORIGINS` | Allowed browser origins | `http://localhost:5173,...` |
| `STORAGE_DIR` | Local artifact root | `./storage` |
| `MAX_UPLOAD_SIZE_MB` | Upload size limit | `25` |
| `LLM_PROVIDER` | `none`, `openai`, `gemini`, or `anthropic` | `none` |
| `LLM_API_KEY` | Provider key (backend only) | empty |
| `LLM_MODEL` | Optional model override | empty |

## Production Checklist
- Use PostgreSQL with backups instead of SQLite.
- Run behind TLS reverse proxy (Nginx/Caddy/Traefik).
- Persist `./storage` on durable volume or swap `StorageBackend` for S3/GCS.
- Set explicit `SECRET_KEY` so JWT tokens remain valid across restarts.
