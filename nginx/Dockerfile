FROM node:20-alpine AS build

WORKDIR /app/frontend
ARG REACT_APP_API_URL=/
ENV REACT_APP_API_URL=$REACT_APP_API_URL

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM nginx:1.27-alpine
RUN apk add --no-cache openssl
COPY nginx/nginx.conf /etc/nginx/conf.d/default.conf
COPY nginx/generate-dev-cert.sh /docker-entrypoint.d/40-generate-dev-cert.sh
RUN chmod +x /docker-entrypoint.d/40-generate-dev-cert.sh
COPY --from=build /app/frontend/build /usr/share/nginx/html
