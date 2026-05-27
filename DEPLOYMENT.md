# Production Deployment Guide

## Overview
This guide covers production deployment for the Long-Term Memory AI Assistant.

## Prerequisites

- PostgreSQL 14+ with pgvector extension
- Redis (optional, for caching)
- Docker (for containerized deployment)
- Domain name with SSL (for production)

## Environment Setup

Create a `.env` file in the `backend/` directory:

```env
# Environment
ENVIRONMENT=production
DEBUG=false

# Database
DATABASE_URL=postgresql+asyncpg://user:pass@host:5432/dbname
DB_POOL_SIZE=20
DB_MAX_OVERFLOW=40

# Supabase
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_ANON_KEY=your_anon_key
SUPABASE_SERVICE_ROLE_KEY=your_service_key

# LLM
ZHIPUAI_API_KEY=your_api_key

# Security
CORS_ORIGINS=https://yourdomain.com
```

## Database Setup

1. Create PostgreSQL database
2. Enable pgvector extension:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   ```
3. Run migrations:
   ```bash
   cd backend
   alembic upgrade head
   ```

## Docker Deployment

### Build and Run with Docker Compose

```bash
# Build images
docker-compose -f docker-compose.prod.yml build

# Start services
docker-compose -f docker-compose.prod.yml up -d

# View logs
docker-compose -f docker-compose.prod.yml logs -f
```

## Monitoring

### Health Checks

- `/health` - Basic health status
- `/ready` - Readiness check for Kubernetes
- `/metrics` - Prometheus metrics

### Logging

Structured JSON logging is enabled by default. Logs include:
- Request metrics
- LLM call tracking
- Error details
- System health

### Prometheus Metrics

Available at `/metrics`:
- `http_requests_total`
- `http_request_duration_seconds`
- `llm_calls_total`
- `memory_created_total`

## Security Best Practices

1. Always use HTTPS
2. Restrict CORS origins
3. Use environment variables for secrets
4. Run containers as non-root users
5. Keep dependencies updated
6. Use firewall rules
7. Enable rate limiting

## Scaling Considerations

- Database connection pooling
- Redis caching for frequent retrievals
- Multiple workers for Uvicorn
- Horizontal scaling with Kubernetes
