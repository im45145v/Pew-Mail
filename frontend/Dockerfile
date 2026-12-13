# Production image for the frontend: build with Vite, serve with nginx.
#   docker build --build-arg VITE_API_URL=/api -t pew-mail-frontend frontend

# --- Build stage (needs devDependencies: TypeScript, Vite) ---
FROM node:22-alpine AS builder

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY . .

# Base URL the browser uses to reach the backend, baked in at build time.
# "/api" goes through the nginx proxy in nginx.conf (same origin, no CORS).
ARG VITE_API_URL=/api
ENV VITE_API_URL=$VITE_API_URL

RUN npm run build

# --- Runtime stage ---
FROM nginx:alpine

COPY nginx.conf /etc/nginx/nginx.conf
COPY --from=builder /app/dist /usr/share/nginx/html

# Run as the image's unprivileged nginx user; it listens on 8080 (ports
# below 1024 need root) and keeps its pid file in /tmp (see nginx.conf).
# (nginx -t runs as root and leaves a root-owned pid file behind; remove it)
RUN nginx -t \
    && rm -f /tmp/nginx.pid \
    && chown -R nginx:nginx /usr/share/nginx/html /var/cache/nginx

USER nginx

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://127.0.0.1:8080/ || exit 1

CMD ["nginx", "-g", "daemon off;"]
