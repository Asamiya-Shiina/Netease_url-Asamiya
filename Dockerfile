FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DATA_DIR=/data

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py ./
COPY src ./src
COPY templates ./templates
COPY static ./static
COPY LICENSE ./

# 运行目录固定为 /data，使 downloads、cookie.txt、music_api.log 都落在挂载目录内
RUN groupadd --gid 1000 appuser \
    && useradd --create-home --uid 1000 --gid 1000 appuser \
    && mkdir -p /data \
    && chown -R appuser:appuser /data
WORKDIR /data
USER appuser

EXPOSE 5000

CMD ["python", "/app/main.py"]
