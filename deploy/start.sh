#!/bin/sh
# Fills PORT and LINDBLUM_BASE_PATH (with both slashes) into the nginx config and the 404 page, then runs nginx.
set -eu
case "$LINDBLUM_BASE_PATH" in /*/|/) ;; *) echo "LINDBLUM_BASE_PATH must start and end with /" >&2; exit 1 ;; esac
sed "s|@PORT@|$PORT|g; s|@BASE@|$LINDBLUM_BASE_PATH|g" /etc/nginx/site.conf > /tmp/nginx.conf
# At a domain root the app's own location is `/`, so the catch-all 404 for other paths is not needed.
if [ "$LINDBLUM_BASE_PATH" = / ]; then sed -i '/# catch-all/d' /tmp/nginx.conf; fi
sed "s|@BASE@|$LINDBLUM_BASE_PATH|g" /srv/404.html > /tmp/404.html
exec nginx -e /dev/stderr -c /tmp/nginx.conf -g 'daemon off;'
