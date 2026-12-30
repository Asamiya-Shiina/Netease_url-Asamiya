ARG BASE_IMAGE=python:3.12-slim
FROM ${BASE_IMAGE}

ARG APT_MIRROR=https://mirrors.jlu.edu.cn
ARG PIP_INDEX_URL=https://mirrors.jlu.edu.cn/pypi/simple/

RUN set -eux; \
    for f in /etc/apt/sources.list.d/debian.sources /etc/apt/sources.list; do \
        if [ -f "$f" ]; then \
            sed -i \
                -e "s|http://deb.debian.org|${APT_MIRROR}|g" \
                -e "s|https://deb.debian.org|${APT_MIRROR}|g" \
                -e "s|http://security.debian.org|${APT_MIRROR}|g" \
                -e "s|https://security.debian.org|${APT_MIRROR}|g" \
                "$f"; \
        fi; \
    done; \
    apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DATA_DIR=/data

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir --index-url "${PIP_INDEX_URL}" -r requirements.txt

COPY main.py ./
COPY src ./src
COPY templates ./templates
COPY static ./static
COPY LICENSE ./

# 运行目录固定为 /data，使 downloads、cookie.txt、music_api.log 都落在挂载目录内
RUN groupadd --gid 1000 appuser \
    && useradd --create-home --uid 1000 --gid 1000 appuser \
    && mkdir -p /data \
    && chmod -R a+rX /app \
    && chown -R appuser:appuser /data
WORKDIR /data
USER appuser

EXPOSE 5000

CMD ["python", "/app/main.py"]
