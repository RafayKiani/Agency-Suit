FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt requirements-google.txt ./
RUN pip install --no-cache-dir --only-binary=:all: \
      -r requirements.txt -r requirements-google.txt
COPY . .
RUN useradd --create-home appuser && chown -R appuser /app
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health')"
CMD ["python", "main.py", "serve", "--host", "0.0.0.0", "--port", "8000"]
