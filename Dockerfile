# Hermes-compatible Python runtime. Cardinal's skill files follow the Hermes/Agent Skills standard.
# Adapted from https://github.com/NousResearch/hermes-agent — pin and install the upstream Hermes runtime with its messaging dependencies.
# Adapted from https://tailscale.com/docs/install/cloud/cloudrun — copy the official Tailscale binaries into the final non-root image.
FROM python:3.12-slim AS builder
WORKDIR /build
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml .
COPY src ./src
ARG HERMES_GIT_TAG=v2026.9.24
RUN pip install --no-cache-dir --prefix=/install . \
    && pip install --no-cache-dir "uv>=0.9,<1" \
    && git clone --branch "${HERMES_GIT_TAG}" --depth 1 https://github.com/NousResearch/hermes-agent.git /build/hermes-agent \
    && cd /build/hermes-agent \
    && UV_PROJECT_ENVIRONMENT=/opt/hermes-venv uv sync --python /usr/local/bin/python3.12 --frozen --no-dev --extra messaging

FROM tailscale/tailscale:stable AS tailscale
FROM python:3.12-slim
RUN groupadd --gid 1000 cardinal && useradd --uid 1000 --gid 1000 --create-home cardinal \
    && apt-get update && apt-get install -y --no-install-recommends ca-certificates libcap2-bin tini \
    && rm -rf /var/lib/apt/lists/*
COPY --from=builder /install /usr/local
COPY --from=builder /opt/hermes-venv /opt/hermes-venv
COPY --from=builder /build/hermes-agent /build/hermes-agent
COPY --from=tailscale /usr/local/bin/tailscale /usr/local/bin/tailscale
COPY --from=tailscale /usr/local/bin/tailscaled /usr/local/bin/tailscaled
WORKDIR /app
COPY --chown=cardinal:cardinal src ./src
COPY --chown=cardinal:cardinal skills ./skills
COPY --chown=cardinal:cardinal hermes ./hermes
COPY --chown=cardinal:cardinal personalization ./personalization
COPY --chown=cardinal:cardinal scripts/entrypoint.sh /app/entrypoint.sh
COPY --chown=cardinal:cardinal scripts/configure_hermes.sh /app/configure_hermes.sh
COPY --chown=cardinal:cardinal scripts/run_hermes_job.py /app/run_hermes_job.py
COPY --chown=cardinal:cardinal scripts/web_ui.py /app/web_ui.py
RUN chmod 0555 /app/entrypoint.sh /app/configure_hermes.sh /app/run_hermes_job.py && mkdir -p /var/lib/cardinal /var/run/tailscale /var/lib/tailscale \
    && chown -R cardinal:cardinal /var/lib/cardinal /var/run/tailscale /var/lib/tailscale
USER 1000:1000
ENV PATH="/opt/hermes-venv/bin:${PATH}" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=8080
EXPOSE 8080
ENTRYPOINT ["/usr/bin/tini", "--", "/app/entrypoint.sh"]
