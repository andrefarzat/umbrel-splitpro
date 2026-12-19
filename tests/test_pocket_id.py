"""Static package checks; no Docker or live Umbrel is required."""
import pathlib
import re
import unittest

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "farzat-pocket-id"
STORE = yaml.safe_load((ROOT / "umbrel-app-store.yml").read_text())
MANIFEST = yaml.safe_load((APP / "umbrel-app.yml").read_text())
COMPOSE = yaml.safe_load((APP / "docker-compose.yml").read_text())
SERVICES = COMPOSE["services"]
SERVER = SERVICES["server"]
PROXY = SERVICES["app_proxy"]["environment"]


class PocketIdPackageTests(unittest.TestCase):
    def test_manifest_and_proxy(self):
        self.assertEqual(MANIFEST["id"], APP.name)
        self.assertTrue(APP.name.startswith(STORE["id"] + "-"))
        self.assertEqual(MANIFEST["storage"]["dataRoot"], "data")
        self.assertTrue(MANIFEST["requiresHttps"])
        self.assertEqual(MANIFEST["port"], 35874)
        self.assertNotEqual(MANIFEST["port"], yaml.safe_load(
            (ROOT / "farzat-splitpro/umbrel-app.yml").read_text())["port"])
        self.assertEqual(PROXY["APP_HOST"], APP.name + "_server_1")
        self.assertEqual(PROXY["APP_PORT"], 1411)
        self.assertEqual(SERVER["environment"]["PORT"], "1411")
        for entry in MANIFEST["environment"]:
            self.assertTrue(set(entry["services"]) <= SERVICES.keys())

    def test_security_and_persistence(self):
        self.assertNotEqual(PROXY.get("PROXY_AUTH_ADD"), "false")
        paths = set(PROXY["PROXY_AUTH_WHITELIST"].split(","))
        self.assertEqual(paths, {
            "/.well-known/openid-configuration",
            "/.well-known/oauth-authorization-server",
            "/.well-known/jwks.json",
            "/api/oidc/token",
            "/api/oidc/userinfo",
        })
        self.assertEqual(SERVER["user"], "1000:1000")
        self.assertEqual(SERVER["environment"]["TRUST_PROXY"], "false")
        self.assertIn("${APP_SEED:?", SERVER["environment"]["ENCRYPTION_KEY"])
        self.assertTrue(SERVER["environment"]["APP_URL"].startswith("https://"))
        self.assertRegex(SERVER["image"], r":v3\.2\.0-debian@sha256:[a-f0-9]{64}$")
        for key in ["ports", "privileged", "network_mode", "build", "cap_add", "devices"]:
            self.assertNotIn(key, SERVER)
        for mount in SERVER["volumes"]:
            source, target = mount.split(":")
            self.assertTrue(source.startswith("${APP_DATA_DIR}/data/"))
            self.assertTrue((APP / source.replace("${APP_DATA_DIR}/", "") / ".gitkeep").is_file())
            self.assertIn(target, ["/app/data", "/app/cache"])
        self.assertEqual(MANIFEST["backupIgnore"], ["data/cache/*"])
        self.assertEqual(SERVER["healthcheck"]["test"], ["CMD", "/app/pocket-id", "healthcheck"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
