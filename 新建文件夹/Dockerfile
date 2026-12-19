FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DEMO_HOST=0.0.0.0 \
    PORT=8765

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8765

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import os,urllib.request; p=os.environ.get('DEMO_PORT') or os.environ.get('PORT') or '8765'; urllib.request.urlopen('http://127.0.0.1:'+p+'/healthz',timeout=3)"

CMD ["python", "app.py"]
