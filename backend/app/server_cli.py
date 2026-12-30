"""Single-worker Linux server launcher; loads .env using Pydantic."""
import sys
import uvicorn
from app.config import settings


def main():
    cert, key = settings.c2v_api_tls_cert, settings.c2v_api_tls_key
    if bool(cert) != bool(key):
        raise SystemExit("Set both C2V_API_TLS_CERT and C2V_API_TLS_KEY")
    if settings.c2v_api_host != "127.0.0.1" and not cert:
        print("WARNING: Remote HTTP is not encrypted. Use HTTPS or a protected network.", file=sys.stderr)
    uvicorn.run("app.main:app", host=settings.c2v_api_host,
                port=settings.c2v_api_port, workers=1,
                ssl_certfile=cert or None, ssl_keyfile=key or None)


if __name__ == "__main__":
    main()
