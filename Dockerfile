# The prediction API. Only the model and the code that serves it go in the image.
FROM python:3.12-slim
WORKDIR /app
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt
COPY standby/__init__.py standby/config.py standby/
COPY standby/ml/ standby/ml/
COPY models/ models/
RUN useradd --create-home app
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"]
CMD ["uvicorn", "standby.ml.api:app", "--host", "0.0.0.0", "--port", "8000"]
