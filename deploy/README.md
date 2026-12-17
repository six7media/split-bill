# Deployment

- `nginx.conf`: the server inside the container. The shared Caddy edge in front adds TLS, the other security headers and,
  on the demo host, `noindex`. It keeps the path prefix (`/split/`).
- `production.json`: what Chocobo-Forest runs for a signed release (Lindblum `lib/appconfig.py`).
- `../lindblum.yml`: read by Mognet-Central's demo deployer.
