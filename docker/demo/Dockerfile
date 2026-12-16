FROM ghcr.io/astral-sh/uv:0.13.15 AS uv
FROM python:3.12-slim

COPY --from=uv /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /opt/job-agent
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY src/app ./src/app
RUN uv sync --locked --no-dev --no-editable \
    && groupadd --gid 10000 demo \
    && useradd --uid 10001 --gid demo --no-create-home demo-app \
    && useradd --uid 10002 --gid demo --no-create-home demo-receiver \
    && install -d -m 700 -o 10001 -g 10000 /var/lib/demo \
    && install -d -m 700 -o 10001 -g 10000 /var/lib/openai \
    && install -d -m 700 -o 10002 -g 10000 /var/lib/receiver \
    && install -d -m 750 -o 10002 -g 10000 /run/demo-receiver
USER 10001:10000
ENTRYPOINT ["/opt/job-agent/.venv/bin/python", "-m", "app.docker_demo"]
