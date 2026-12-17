# Static site served by nginx. The build uses relative URLs, so the same image serves at the demo's /split/ and at a
# production domain's root: LINDBLUM_BASE_PATH (with both slashes) and PORT are set at run time.
FROM docker.io/library/node:26-slim@sha256:162e49f454d1aae9f0eaf79a79b81d26bb1adc3f0a8d696c1edeee2247bd5ca3 AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build && sed -i 's|"\./|"@BASE@|g' dist/404.html

FROM docker.io/library/alpine:3.24@sha256:0f49f331d9212aff11b932863be4eb01cdf962969aa86dab7d1ee21ac6f5f52b
# `upgrade` brings security fixes newer than the pinned base image.
RUN apk upgrade --no-cache && apk add --no-cache nginx
COPY deploy/nginx.conf /etc/nginx/site.conf
COPY --from=build /app/dist /srv
ENV PORT=8080 LINDBLUM_BASE_PATH=/split/
COPY deploy/start.sh /usr/local/bin/start.sh
USER 1000
CMD ["/usr/local/bin/start.sh"]
