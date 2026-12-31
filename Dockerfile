ARG BASE_IMAGE=python:3.12-slim
FROM ${BASE_IMAGE}

ARG APT_MIRROR=https://mirrors.jlu.edu.cn
ARG PIP_INDEX_URL=https://mirrors.jlu.edu.cn/pypi/simple/
# 空格分隔的备用 PyPI 源：主源不可用或重定向目标无法访问时依次尝试
ARG PIP_FALLBACK_INDEX_URLS=https://pypi.tuna.tsinghua.edu.cn/simple https://mirrors.aliyun.com/pypi/simple/ https://pypi.org/simple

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
RUN set -eux; \
    installed=0; \
    for idx in "${PIP_INDEX_URL}" ${PIP_FALLBACK_INDEX_URLS}; do \
        echo ">>> pip install using index: ${idx}"; \
        if pip install --no-cache-dir --timeout 30 --retries 2 --index-url "${idx}" -r requirements.txt; then \
            installed=1; \
            break; \
        fi; \
    done; \
    [ "${installed}" = 1 ]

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
