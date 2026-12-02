# Backend image. Build it from the repository root (the seed file is copied in too):
#   docker build -f backend/Dockerfile .
FROM python:3.12-slim

# Logs appear immediately, and no .pyc files are written.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# Install dependencies first, so this layer is reused when only the code changes.
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ /app/
COPY seed/ /seed/

# Run as a normal user, not root.
RUN useradd --create-home --uid 10001 appuser \
    && chmod +x /app/entrypoint.sh \
    && chown -R appuser /app
USER appuser

EXPOSE 8000
ENTRYPOINT ["/app/entrypoint.sh"]
