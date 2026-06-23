# Stage 1: Build Python dependencies on Debian
FROM debian:trixie-slim AS python-stage

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-pip \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /tmp
COPY cv_processor/requirements.txt .
RUN python3 -m pip install --no-cache-dir --target=/python_packages -r requirements.txt

# Stage 2: Final n8n image with Python
FROM docker.n8n.io/n8nio/n8n:2.17.5

USER root

# Copy compiled Python packages from stage 1
COPY --from=python-stage /python_packages /usr/local/lib/python3.11/dist-packages
COPY --from=python-stage /usr/bin/python3* /usr/bin/

RUN mkdir -p /opt/cv-agent /data && \
    chown -R node:node /opt/cv-agent /data

WORKDIR /opt/cv-agent
COPY cv_processor/ /opt/cv-agent/

USER node
