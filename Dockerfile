FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY fanart_provider/ ./fanart_provider/
COPY wsgi.py .

RUN useradd --create-home --uid 1000 fanart
USER fanart

# 8083, so this can run alongside providers on 8080 to 8082.
EXPOSE 8083

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8083/health',timeout=3).status==200 else 1)"

# One worker so there is one cache. Threads cover the concurrency.
CMD ["gunicorn", "--bind", "0.0.0.0:8083", "--workers", "1", "--threads", "8", \
     "--access-logfile", "-", "wsgi:app"]
