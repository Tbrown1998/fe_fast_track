# Dockerfile
FROM python:3.14-slim

# no .pyc files, print logs immediately
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LOG_FILE=/app/logs/etl_staging.log

WORKDIR /app

# install dependencies first so this layer is cached between code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# copy the project code
COPY . .

# run as a non-root user
RUN useradd --create-home etl \
    && mkdir -p /app/logs \
    && chown -R etl:etl /app
USER etl

CMD ["python", "main.py"]
