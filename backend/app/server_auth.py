"""Validate credentials consumed by Tinyproxy, microsocks and the .env store."""
import re

from app.config import settings

_TOKEN = re.compile(r"[A-Za-z0-9._~-]{1,128}")


def validate_proxy_auth(username: str, password: str, allow_lan: bool) -> None:
    if not settings.c2v_server_mode:
        return
    if not _TOKEN.fullmatch(username or "") or not _TOKEN.fullmatch(password or ""):
        raise ValueError("Proxy credentials must use 1-128 letters, digits, dots, underscores, tildes or hyphens")
    if allow_lan and settings.server_proxy_bind != "127.0.0.1":
        if len(password) < 16 or password == "proxypass":
            raise ValueError("Remote proxy requires a password of at least 16 characters")
