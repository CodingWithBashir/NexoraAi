# Nexora web app — static Vue build served by nginx, which also proxies /api to the backend.
#   docker build -t nexora-web frontend
#   docker run -p 8080:8080 -e NEXORA_API_UPSTREAM=http://api:8000 nexora-web
FROM node:22-alpine AS build
WORKDIR /src
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
# Leave empty to use same-origin /api (proxied by nginx below).
ARG VITE_API_BASE=""
ENV VITE_API_BASE=$VITE_API_BASE
RUN npm run build

FROM nginx:1.27-alpine
ENV NEXORA_API_UPSTREAM=http://api:8000
COPY deploy/nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /src/dist /usr/share/nginx/html
EXPOSE 8080
