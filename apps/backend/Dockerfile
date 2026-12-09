# Build from the repo root:  docker build -f apps/backend/Dockerfile -t cloudsentinel-backend .
FROM python:3.12-slim
WORKDIR /srv
COPY packages/sentinel-core ./packages/sentinel-core
COPY apps/backend ./apps/backend
RUN pip install --no-cache-dir ./packages/sentinel-core ./apps/backend \
    && useradd --uid 10001 --no-create-home appuser
USER appuser
WORKDIR /srv/apps/backend
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
