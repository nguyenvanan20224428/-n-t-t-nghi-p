FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /opt/store
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ ./
USER 10001:10001
EXPOSE 8000
CMD ["gunicorn", "--no-control-socket", "--workers", "1", "--threads", "4", "--bind", "0.0.0.0:8000", "app:app"]
