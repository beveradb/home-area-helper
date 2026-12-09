# The pipeline's tools in one image, for builds off the Mac (`hah cloud build`, docs/OPERATIONS.md,
# "Building in the cloud"). Built on the builder itself, keyed by a hash of this file and uv.lock,
# and kept in ECR. Works for arm64 (the Graviton builders) and amd64.
#   docker build -f pipeline/Dockerfile -t homearea-pipeline pipeline
FROM ghcr.io/osgeo/gdal:ubuntu-small-3.13.3 AS tippecanoe
RUN apt-get update && apt-get install -y --no-install-recommends build-essential git ca-certificates libsqlite3-dev zlib1g-dev \
 && git clone --depth 1 --branch 2.79.0 https://github.com/felt/tippecanoe /src/tippecanoe \
 && make -C /src/tippecanoe -j"$(nproc)" && make -C /src/tippecanoe install PREFIX=/opt/tippecanoe

FROM ghcr.io/osgeo/gdal:ubuntu-small-3.13.3
ARG PMTILES_VERSION=1.31.2
ENV DEBIAN_FRONTEND=noninteractive \
    UV_CACHE_DIR=/opt/uv-cache \
    UV_PYTHON_INSTALL_DIR=/opt/uv-python \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends \
      osmium-tool p7zip-full libarchive-tools git curl unzip jq ca-certificates libsqlite3-0 zlib1g \
 && rm -rf /var/lib/apt/lists/*
COPY --from=tippecanoe /opt/tippecanoe/bin/ /usr/local/bin/
# Node, for `hah plausible` (the app's own engine searches the build before it's published)
COPY --from=node:22-bookworm-slim /usr/local/bin/node /usr/local/bin/node
COPY --from=node:22-bookworm-slim /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s ../lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm && ln -s ../lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
 && node --version && npm --version
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/
RUN set -eux; arch="$(uname -m)"; \
    case "$arch" in aarch64) pm=arm64; rc=arm64 ;; x86_64) pm=x86_64; rc=amd64 ;; *) exit 1 ;; esac; \
    curl -fsSL "https://github.com/protomaps/go-pmtiles/releases/download/v${PMTILES_VERSION}/go-pmtiles_${PMTILES_VERSION}_Linux_${pm}.tar.gz" | tar -xz -C /usr/local/bin pmtiles; \
    curl -fsSL -o /tmp/rclone.zip "https://downloads.rclone.org/rclone-current-linux-${rc}.zip"; \
    unzip -q -j /tmp/rclone.zip '*/rclone' -d /usr/local/bin; rm /tmp/rclone.zip; \
    pmtiles version; rclone version | head -1; tippecanoe --version; osmium --version | head -1; ogr2ogr --version
# Python and the locked dependencies, so a run's `uv sync` only links them
COPY pyproject.toml uv.lock /opt/hah/
RUN cd /opt/hah && uv python install 3.13 && uv sync --frozen --no-install-project --no-dev -p 3.13 && rm -rf /opt/hah/.venv
WORKDIR /work
