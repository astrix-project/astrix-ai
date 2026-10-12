# Multi-stage lightweight production image for Astrix AI
FROM python:3.11-slim

LABEL maintainer="Astrix AI Team <contact@astrix.dev>"
LABEL description="Astrix AI - Deterministic Compiler Core & Server"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

WORKDIR /app

# Install base build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source tree
COPY . .

# Install package in editable/local mode
RUN pip install --no-cache-dir -e .

EXPOSE 8000

# Default command: launch local API server
CMD ["python", "server.py"]
