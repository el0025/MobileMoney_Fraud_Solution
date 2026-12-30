FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN addgroup --system app && adduser --system --ingroup app --no-create-home app

COPY --chown=app:app backend/ ./backend/
COPY --chown=app:app docs/openapi.json ./docs/openapi.json
WORKDIR /app/backend

USER app
EXPOSE 5000

CMD ["sh", "-c", "alembic upgrade head && gunicorn -c gunicorn.conf.py app:app"]
