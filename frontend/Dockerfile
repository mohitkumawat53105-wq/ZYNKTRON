# MavRoutiq React frontend: Vite production build served by nginx.
# Build context is ./frontend (see docker-compose.yml).

# ── Stage 1: build ──────────────────────────────────────────
FROM node:24-alpine AS build

WORKDIR /src

# Install from the lock file first so dependency layers stay cached.
COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# The bundle talks to the API through the same origin: nginx proxies /api/
# to the backend. No token is baked in — nginx injects it at the edge.
ARG VITE_API_BASE_URL=/api
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}
RUN npm run build

# ── Stage 2: serve ──────────────────────────────────────────
FROM nginx:1.27-alpine AS serve

COPY --from=build /src/dist /usr/share/nginx/html

# The reverse-proxy config is mounted at runtime (docker-compose picks the
# http or tls template via NGINX_ENVSUBST_TEMPLATE_DIR), so the image ships
# only a placeholder that nginx replaces on start.
RUN printf 'server { listen 80; return 404; }\n' > /etc/nginx/conf.d/default.conf

EXPOSE 80
