import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

# Isolated temporary DB; never touch a user installation.
_tmp = tempfile.TemporaryDirectory()
os.environ["DATA_DIR"] = _tmp.name
os.environ["CONFIGS_DIR"] = str(Path(_tmp.name) / "configs")
os.environ["DB_PATH"] = str(Path(_tmp.name) / "test.db")
os.environ["C2V_SERVER_MODE"] = "false"

from fastapi.testclient import TestClient
from app.config import settings
from app.main import app
from app.database import init_db, SessionLocal
from app.docker_manager import DockerManager
from app.models import ProxyPool, VpnConfig
from app import settings_store
from app.services.vpn_service import get_next_free_port
from app.server_auth import validate_proxy_auth


class ServerTests(unittest.TestCase):
    def test_api_and_custom_config(self):
        init_db()
        with patch.object(settings, "api_key", "test-api-key"):
            client = TestClient(app)
            self.assertEqual(client.get("/").status_code, 200)
            self.assertEqual(client.get("/static/server.js").status_code, 200)
            self.assertEqual(client.get("/api/configs").status_code, 401)
            headers = {"X-API-Key": "test-api-key"}
            result = client.post("/api/configs/import", headers=headers,
                                 files={"file": ("sample.ovpn", b"client\n", "text/plain")})
            self.assertEqual(result.status_code, 200, result.text)
            result = client.post("/api/proxies", headers=headers, json={
                "name": "Example", "vpn_config_id": result.json()["id"],
                "vpn_provider": "custom", "vpn_username": "custom-user",
                "vpn_password": "custom-password", "rotate_interval_seconds": 90,
                "allow_lan": False})
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.json()["vpn_username"], "custom-user")
            self.assertEqual(result.json()["rotate_interval_seconds"], 90)

    def test_server_binding(self):
        manager = DockerManager()
        manager._client = MagicMock()
        manager.ensure_network = MagicMock()
        manager.ensure_image = MagicMock()
        manager.remove_container_by_name = MagicMock()
        manager.stop_proxy_container = MagicMock()
        config = Path(_tmp.name) / "example.ovpn"
        config.write_text("client\n")
        proxy = ProxyPool(id=1, port=30001, proxy_username="user",
                          proxy_password="strong-secret", allow_lan=False,
                          vpn_provider="custom", vpn_username="vpn", vpn_password="secret")
        vpn = VpnConfig(filepath=str(config))
        with patch.object(settings, "c2v_server_mode", True):
            manager.start_proxy_container(MagicMock(), proxy, vpn)
        kwargs = manager._client.containers.run.call_args.kwargs
        self.assertEqual(kwargs["ports"], {"1080/tcp": ("127.0.0.1", 30001),
                                          "3128/tcp": ("127.0.0.1", 40001)})
        self.assertEqual(kwargs["environment"]["ALLOW_LAN"], "1")
        self.assertEqual(kwargs["environment"]["C2V_SERVER_MODE"], "1")
        self.assertEqual(kwargs["environment"]["VPN_DNS"], settings.server_vpn_dns)
        self.assertEqual(kwargs["sysctls"]["net.ipv4.conf.all.rp_filter"], "2")
        self.assertEqual(kwargs["cap_add"], ["NET_ADMIN"])

    def test_public_bind_reuses_existing_auth(self):
        manager = DockerManager()
        manager._client = MagicMock()
        manager.ensure_network = MagicMock()
        manager.ensure_image = MagicMock()
        manager.remove_container_by_name = MagicMock()
        manager.stop_proxy_container = MagicMock()
        config = Path(_tmp.name) / "public.ovpn"
        config.write_text("client\n")
        proxy = ProxyPool(id=2, port=30002, proxy_username="proxyuser",
                          proxy_password="test-password-long-enough", allow_lan=True,
                          vpn_provider="custom", vpn_username="vpn", vpn_password="secret")
        with patch.object(settings, "c2v_server_mode", True), patch.object(settings, "server_proxy_bind", "192.0.2.10"):
            manager.start_proxy_container(MagicMock(), proxy, VpnConfig(filepath=str(config)))
            kwargs = manager._client.containers.run.call_args.kwargs
            self.assertEqual(kwargs["ports"]["3128/tcp"], ("192.0.2.10", 40002))
            self.assertEqual(kwargs["environment"]["PROXY_PASS"], proxy.proxy_password)
            with self.assertRaises(ValueError):
                validate_proxy_auth("proxyuser", "proxypass", True)
            with self.assertRaises(ValueError):
                validate_proxy_auth("user\n", "long-password-for-test", True)

    def test_port_range(self):
        init_db()
        with SessionLocal() as db, patch.object(settings, "c2v_server_mode", True), patch.object(settings, "server_proxy_max_port", 30100):
            self.assertLessEqual(get_next_free_port(db), 30100)
            with self.assertRaises(ValueError):
                get_next_free_port(db, start=30101)

    def test_new_proxies_use_default_auth(self):
        init_db()
        client = TestClient(app)
        with patch.object(settings, "api_key", "test-api-key"), patch.object(settings, "c2v_server_mode", True), patch.object(settings, "server_proxy_bind", "192.0.2.10"), patch.object(settings, "allow_lan", True), patch.object(settings, "default_proxy_pass", "same-strong-test-password"):
            headers = {"X-API-Key": "test-api-key"}
            result = client.post("/api/configs/import", headers=headers,
                                 files={"file": ("shared.ovpn", b"client\n", "text/plain")})
            self.assertEqual(result.status_code, 200, result.text)
            cfg = result.json()["id"]
            first = client.post("/api/proxies", headers=headers, json={"name": "First", "vpn_config_id": cfg})
            second = client.post("/api/proxies", headers=headers, json={"name": "Second", "vpn_config_id": cfg})
            self.assertEqual(first.status_code, 200, first.text)
            self.assertEqual(second.status_code, 200, second.text)
            a, b = first.json(), second.json()
            self.assertEqual(a["proxy_password"], b["proxy_password"])
            self.assertNotEqual(a["port"], b["port"])
            self.assertTrue(a["http_proxy_url"].endswith(f"@192.0.2.10:{a['http_port']}"))
            bad = client.patch(f"/api/proxies/{b['id']}", headers=headers, json={"proxy_password": "short"})
            self.assertEqual(bad.status_code, 400)
            updated = client.patch(f"/api/proxies/{b['id']}", headers=headers, json={"proxy_password": "another-strong-password"})
            self.assertEqual(updated.status_code, 200, updated.text)
            self.assertEqual(updated.json()["proxy_password"], "another-strong-password")

    def test_settings_preserve_key(self):
        path = Path(_tmp.name) / ".env"
        path.write_text("API_KEY=existing\nSERVER_PROXY_BIND=127.0.0.1\n")
        with patch.object(settings_store, "_env_path", return_value=path):
            settings_store.save_env_settings(vpn_username="user")
            self.assertEqual(settings_store.load_env_file()["API_KEY"], "existing")
            self.assertEqual(settings_store.load_env_file()["SERVER_PROXY_BIND"], "127.0.0.1")

    def test_server_refuses_missing_key(self):
        with patch.object(settings, "c2v_server_mode", True), patch.object(settings, "api_key", ""):
            with self.assertRaisesRegex(RuntimeError, "API_KEY"):
                with TestClient(app):
                    pass


if __name__ == "__main__":
    unittest.main()
