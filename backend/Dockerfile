FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./backend/
COPY docs/openapi.json ./docs/openapi.json
WORKDIR /app/backend

EXPOSE 5000

CMD ["sh", "-c", "alembic upgrade head && gunicorn -c gunicorn.conf.py app:app"]
