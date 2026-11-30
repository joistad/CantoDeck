# StrokeDeck: front end + API in one container.
# Works on Render (Docker web service) and Google Cloud Run. Listens on $PORT.
FROM python:3.12-slim

WORKDIR /app
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend /app/backend
RUN python /app/backend/scripts/fetch_cccanto.py \
 && cd /app/backend && python -c "from app.lexicon import build_lexicon_db; build_lexicon_db()"

COPY index.html /app/static/index.html
COPY assets /app/static/assets

ENV STATIC_DIR=/app/static \
    PORT=8000 \
    PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --app-dir /app/backend --host 0.0.0.0 --port ${PORT}"]
