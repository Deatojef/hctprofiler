# HCT Profiler: Next.js UI + Python engine + Argyll colprof
FROM node:22-bookworm-slim AS ui
WORKDIR /src
ENV NEXT_TELEMETRY_DISABLED=1
COPY package.json package-lock.json ./
RUN npm ci
COPY next.config.ts tsconfig.json postcss.config.mjs eslint.config.mjs ./
COPY src ./src
RUN npm run build

FROM python:3.12-slim-bookworm AS runtime
ARG TARGETARCH
ENV PYTHONUNBUFFERED=1 \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=43147 \
    HOSTNAME=0.0.0.0 \
    NODE_ENV=production \
    PATH="/opt/argyll/bin:${PATH}"

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
      ca-certificates \
      curl \
      libx11-6 \
      libxext6 \
      libxrandr2 \
      libxxf86vm1 \
      libxinerama1 \
      libxss1 \
    && rm -rf /var/lib/apt/lists/*

COPY scripts/install-argyll-docker.sh /tmp/install-argyll-docker.sh
RUN chmod +x /tmp/install-argyll-docker.sh \
    && TARGETARCH="${TARGETARCH}" /tmp/install-argyll-docker.sh \
    && rm -f /tmp/install-argyll-docker.sh \
    && apt-get purge -y curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ui /usr/local/bin/node /usr/local/bin/node

WORKDIR /app
COPY engine/requirements.txt engine/requirements.txt
RUN pip install --no-cache-dir -r engine/requirements.txt

COPY --from=ui /src/.next/standalone ./
COPY --from=ui /src/.next/static ./.next/static
COPY engine ./engine
COPY samples ./samples
COPY docker-entrypoint.sh /app/docker-entrypoint.sh
RUN chmod +x /app/docker-entrypoint.sh \
    && adduser --disabled-password --gecos "" --uid 1000 hct \
    && chown -R hct:hct /app

USER hct
EXPOSE 43147
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD node -e "fetch('http://127.0.0.1:43147/').then((r)=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"
ENTRYPOINT ["/app/docker-entrypoint.sh"]
