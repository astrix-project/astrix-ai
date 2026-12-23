# Astrix AI CLI image: runs `astrix check` against a mounted workspace.
#   docker build -t astrix-ai .
#   docker run --rm -v "$PWD:/workspace:ro" astrix-ai            # astrix check /workspace
#   docker run --rm -v "$PWD:/workspace:ro" astrix-ai audit /workspace
FROM python:3.11-slim

LABEL org.opencontainers.image.title="Astrix AI CLI" \
      org.opencontainers.image.description="Astrix AI local code verification CLI" \
      org.opencontainers.image.licenses="MIT"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /src

# Only the files needed to build the package (see .dockerignore).
COPY pyproject.toml README.md LICENSE ./
COPY astrix ./astrix
RUN pip install . && rm -rf /src

RUN useradd --create-home --uid 10001 astrix
USER astrix
WORKDIR /workspace

ENTRYPOINT ["astrix"]
CMD ["check", "/workspace"]
