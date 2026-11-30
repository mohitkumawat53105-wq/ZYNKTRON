# TLS certificates

Mount point used by the `tls` nginx profile (`NGINX_TEMPLATE=tls`).
Expected files:

| File            | Contents                              |
| --------------- | ------------------------------------- |
| `fullchain.pem` | server certificate + chain           |
| `privkey.pem`   | private key                           |

Neither file is committed (see the repository `.gitignore`).

## Production

Use certbot on the host and copy/symlink the live certs in, or any ACME
client that writes `fullchain.pem`/`privkey.pem`:

```bash
sudo certbot certonly --webroot -w /var/www/certbot -d your.domain.example
sudo cp /etc/letsencrypt/live/your.domain.example/{fullchain.pem,privkey.pem} \
   deploy/nginx/tls/certs/
```

The HTTP profile exposes `/.well-known/acme-challenge/` via
`/var/www/certbot` for renewal when you terminate TLS here.

## Self-signed (lab / demo only)

```bash
openssl req -x509 -nodes -newkey rsa:2048 -days 30 \
  -keyout privkey.pem -out fullchain.pem \
  -subj "/CN=localhost" \
  -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
```

Browsers will warn — that is expected for a self-signed certificate.
