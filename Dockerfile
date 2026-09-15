FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ app/
COPY data/ data/
COPY scripts/ scripts/

# Build-time: generate synthetic data + train the baseline delay model so
# the image is servable out of the box. In production this step is
# replaced by pulling a versioned model artifact from the MLflow
# model registry (see docs/architecture.md).
RUN python scripts/generate_synthetic_data.py && python scripts/train_delay_model.py

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
