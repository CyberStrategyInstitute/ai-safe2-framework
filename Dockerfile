FROM python:3.15-slim

WORKDIR /app

# Install the package with the Gateway runtime extra (fastapi, uvicorn, redis,
# prometheus-client, pyyaml). Hatchling validates the readme and every path in
# [tool.hatch.build.targets.wheel] (packages + force-include), so all of them
# must be in the build context before `pip install` runs.
COPY pyproject.toml README.md MIGRATION.md LICENSE LICENSE-MIT LICENSE-APACHE-2.0 ./
COPY safe2/ ./safe2/
COPY scanner/ ./scanner/
COPY aisafe2_mcp_tools/ ./aisafe2_mcp_tools/
COPY gateway/ ./gateway/
COPY examples/aism-decision-card/ ./examples/aism-decision-card/
COPY examples/aism-remediation/ ./examples/aism-remediation/
COPY examples/challenge-controlled-executor/ ./examples/challenge-controlled-executor/
COPY examples/environment-decision-card/ ./examples/environment-decision-card/
RUN pip install --no-cache-dir ".[gateway]"

COPY config/ ./config/

# Security: Run as non-root
RUN useradd -m -u 1000 gateway && chown -R gateway:gateway /app
USER gateway

EXPOSE 8000

# Point to the correct module inside the gateway folder
CMD ["uvicorn", "gateway.main:app", "--host", "0.0.0.0", "--port", "8000"]
