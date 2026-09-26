FROM python:3.12-slim
# Rasterio's manylinux wheel links GDAL against the system Expat library.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libexpat1 \
    && rm -rf /var/lib/apt/lists/*
COPY tools.txt /opt/ci/tools.txt
COPY dependencies.txt /opt/ci/dependencies.txt
RUN python -m pip download --only-binary=:all: -d /opt/wheels -r /opt/ci/tools.txt -r /opt/ci/dependencies.txt \
    && python -m pip install --no-index --find-links=/opt/wheels -r /opt/ci/tools.txt
# Reviewed MCP lock is separate from the QA bundle (including pytest versions).
COPY mcp-requirements.txt /opt/ci/mcp-requirements.txt
RUN python -m pip download --require-hashes --only-binary=:all: \
    -d /opt/mcp-wheels -r /opt/ci/mcp-requirements.txt
COPY job.py /opt/ci/job.py
USER 65532:65532
WORKDIR /work
ENTRYPOINT ["/usr/local/bin/python", "-I", "/opt/ci/job.py"]
