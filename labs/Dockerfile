FROM python:3.12.8-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    MODELS_DIR=/app/models \
    LAB_DATA=/app/data \
    REPORTS_DIR=/app/reports \
    EVENTS_PATH=/logs/events.jsonl

WORKDIR /app
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY app/ /app/
RUN python -m lab4.make_models && mkdir -p /app/data /app/reports /logs /app/lab5/state

EXPOSE 8080 9999
CMD ["uvicorn", "portal:app", "--host", "0.0.0.0", "--port", "8080"]
