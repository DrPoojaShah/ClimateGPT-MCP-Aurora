# 01A-213: Docker images for the Team Aurora MCP server and the test harness.
#
# Two targets from one file:
#   server   the MCP server over HTTP (the image the partner deploys)
#   harness  the server plus the evaluation runner and the tests
#
# The NASA POWER store is NOT in the image. Mount it (see docker-compose.mcp.yml
# and docs/mcp/01A-213-docker.md). The Climate GPT key is never in the image;
# pass it when you run the harness.
#
# Build from the repository root:
#   docker build -f docker/mcp/Dockerfile --target server  -t team-aurora-mcp-server .
#   docker build -f docker/mcp/Dockerfile --target harness -t team-aurora-mcp-harness .

FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Hash-locked, fully pinned environment (requirements-mcp.in, Python 3.12).
# --no-deps: every dependency is already listed in the lock file.
COPY requirements-mcp.txt ./
RUN pip install --require-hashes --no-deps -r requirements-mcp.txt


FROM base AS server

# Server code and the small tracked data files the tools read.
COPY src ./src
COPY data/processed/pilot_locations.csv \
     data/processed/pilot_pvout_values.csv \
     data/processed/pilot_pvout_api_validation.csv \
     ./data/processed/
COPY docs/limitations/evidence/pilot-places.csv ./docs/limitations/evidence/pilot-places.csv
# Place codes: read only when TEAM_AURORA_PLACE_CODES=on (off by default).
COPY data/processed/place_areas.csv ./data/processed/place_areas.csv
COPY config/place_aliases.csv ./config/place_aliases.csv
COPY data/processed/place_name_clashes.csv ./data/processed/place_name_clashes.csv
COPY config/place_codes_admin1_to_iso3166_2.csv ./config/place_codes_admin1_to_iso3166_2.csv
# GSA records: the validated, hash-pinned snapshot of the 01A-78 release is packaged, as the code
# expects when data/processed/gsa_pvout_records.json is absent. To serve other records, mount a
# records JSON and set GSA_RECORDS_PATH.
COPY tests/fixtures/mcp/gsa_pvout_records_snapshot.json ./tests/fixtures/mcp/gsa_pvout_records_snapshot.json
COPY docs/provenance/gsa_manifest.json ./docs/provenance/gsa_manifest.json

# The NASA POWER store is mounted here, read-only. The default path is used on
# purpose: setting NASA_POWER_STORE changes how list_places() reads places.
RUN mkdir -p /app/data/processed/nasa_power_sprint3 \
 && useradd --system --uid 10001 --no-create-home mcp \
 && chown -R mcp:mcp /app

ENV MCP_TRANSPORT=http \
    MCP_HTTP_HOST=0.0.0.0 \
    MCP_HTTP_PORT=8000

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os,urllib.request as u; u.urlopen('http://127.0.0.1:%s/health' % os.environ.get('MCP_HTTP_PORT','8000'), timeout=4)"

USER mcp
CMD ["python", "-m", "src.mcp.server"]


FROM server AS harness

USER root
COPY scripts ./scripts
COPY tests ./tests
COPY docs/testing ./docs/testing
# The runner keeps its one-run-at-a-time lock in $HOME/.cache/team-aurora. The
# mcp user has no home directory, so HOME is /app; docker-compose.mcp.yml mounts
# a named volume on the lock folder so that separate `compose run` containers
# share one lock.
ENV HOME=/app
RUN mkdir -p /app/out /app/.cache/team-aurora && chown -R mcp:mcp /app
USER mcp

# The runner starts the server itself over stdio inside this container.
# CLIMATEGPT_TEAM_A_KEY is passed at run time, never stored in the image.
ENTRYPOINT ["python", "-m", "scripts.integration.climategpt_mcp_nl"]
