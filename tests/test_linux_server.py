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
from app.database import init_db
from app.docker_manager import DockerManager
from app.models import ProxyPool, VpnConfig
from app import settings_store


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
        self.assertEqual(kwargs["cap_add"], ["NET_ADMIN"])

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
