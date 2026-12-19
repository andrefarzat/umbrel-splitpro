"""Local packaging smoke tests (not a Docker or umbrelOS integration test)."""
import os
import pathlib
import socket
import subprocess
import tempfile
import time
import unittest
import urllib.error
import urllib.request

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "farzat-splitpro"
STORE = yaml.safe_load((ROOT / "umbrel-app-store.yml").read_text())
MANIFEST = yaml.safe_load((APP / "umbrel-app.yml").read_text())
COMPOSE = yaml.safe_load((APP / "docker-compose.yml").read_text())
SERVICES = COMPOSE["services"]
COMMAND = SERVICES["server"]["command"][2].replace("$$", "$")
AUTH_KEYS = (
    "EMAIL_SERVER_HOST FROM_EMAIL EMAIL_SERVER_PORT EMAIL_SERVER_USER "
    "EMAIL_SERVER_PASSWORD GOOGLE_CLIENT_ID GOOGLE_CLIENT_SECRET "
    "OIDC_CLIENT_ID OIDC_CLIENT_SECRET OIDC_WELL_KNOWN_URL "
    "AUTHENTIK_ID AUTHENTIK_SECRET AUTHENTIK_ISSUER "
    "KEYCLOAK_ID KEYCLOAK_SECRET KEYCLOAK_ISSUER"
).split()


class PackageTests(unittest.TestCase):
    def test_manifest(self):
        self.assertEqual(MANIFEST["id"], APP.name)
        self.assertTrue(APP.name.startswith(STORE["id"] + "-"))
        self.assertEqual(MANIFEST["manifestVersion"], 2.0)
        self.assertEqual(MANIFEST["storage"]["dataRoot"], "data")
        self.assertEqual(MANIFEST["port"], 35873)
        self.assertEqual(SERVICES["app_proxy"]["environment"]["APP_HOST"], APP.name + "_server_1")
        self.assertEqual(SERVICES["app_proxy"]["environment"]["APP_PORT"], 3000)
        for entry in MANIFEST["environment"]:
            self.assertTrue(set(entry["services"]) <= SERVICES.keys())

    def test_storage_and_security(self):
        for name, service in SERVICES.items():
            self.assertNotIn("privileged", service, name)
            self.assertNotIn("ports", service, name)
            self.assertNotIn("build", service, name)
            for mount in service.get("volumes", []):
                src = mount.split(":")[0]
                self.assertTrue(src.startswith("${APP_DATA_DIR}/data/"))
                self.assertTrue((APP / src.replace("${APP_DATA_DIR}/", "") / ".gitkeep").is_file())
        db = SERVICES["postgres"]
        server = SERVICES["server"]
        self.assertIn("shared_preload_libraries=pg_cron", db["command"])
        self.assertIn("farzat-splitpro_postgres_1:5432", server["environment"]["DATABASE_URL"])
        self.assertIn("APP_FARZAT_SPLITPRO_POSTGRES_PASSWORD", server["environment"]["DATABASE_URL"])
        self.assertIn("APP_FARZAT_SPLITPRO_NEXTAUTH_SECRET", server["environment"]["NEXTAUTH_SECRET"])
        self.assertIn("@sha256:", server["image"])
        self.assertNotIn(":latest", db["image"])
        self.assertEqual(server["depends_on"]["postgres"]["condition"], "service_healthy")

    def test_shell_syntax(self):
        subprocess.run(["sh", "-n", "-c", COMMAND], check=True)
        subprocess.run(["bash", "-n", str(APP / "exports.sh")], check=True)
        # No provider: no secrets should be written or rendered on the setup page.
        env = {k: v for k, v in os.environ.items() if k not in AUTH_KEYS}
        with tempfile.TemporaryDirectory() as td:
            port_socket = socket.socket()
            port_socket.bind(("127.0.0.1", 0))
            port = port_socket.getsockname()[1]
            port_socket.close()
            command = COMMAND.replace('.listen(3000, "0.0.0.0")', f'.listen({port}, "127.0.0.1")')
            process = subprocess.Popen(["sh", "-c", command], cwd=td, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                base = f"http://127.0.0.1:{port}"
                for _ in range(100):
                    try:
                        with urllib.request.urlopen(base + "/api/healthz", timeout=.3) as response:
                            self.assertEqual(response.status, 200)
                            self.assertIn(b'"status":"setup"', response.read())
                        break
                    except (urllib.error.URLError, OSError):
                        if process.poll() is not None:
                            self.fail("Setup process exited unexpectedly")
                        time.sleep(.03)
                else:
                    self.fail("Setup health endpoint not reachable")
                with urllib.request.urlopen(base, timeout=2) as response:
                    self.assertIn(b"Set up your sign-in", response.read())
                    self.assertEqual(response.headers["Cache-Control"], "no-store")
                with self.assertRaises(urllib.error.HTTPError) as error:
                    urllib.request.urlopen(base + "/api/readyz", timeout=2)
                self.assertEqual(error.exception.code, 503)
                with self.assertRaises(urllib.error.HTTPError) as error:
                    urllib.request.urlopen(urllib.request.Request(base, method="POST"), timeout=2)
                self.assertEqual(error.exception.code, 405)
            finally:
                process.terminate()
                process.communicate(timeout=5)

    def test_configured_provider_delegates_upstream(self):
        env = {k: v for k, v in os.environ.items() if k not in AUTH_KEYS}
        cases = [
            dict(EMAIL_SERVER_HOST="smtp.example.com", FROM_EMAIL="demo@example.com", EMAIL_SERVER_PORT="587"),
            dict(GOOGLE_CLIENT_ID="test", GOOGLE_CLIENT_SECRET="test"),
            dict(OIDC_CLIENT_ID="test", OIDC_CLIENT_SECRET="test", OIDC_WELL_KNOWN_URL="https://example.com/.well-known/openid-configuration"),
            dict(AUTHENTIK_ID="test", AUTHENTIK_SECRET="test", AUTHENTIK_ISSUER="https://example.com/application/o/test"),
            dict(KEYCLOAK_ID="test", KEYCLOAK_SECRET="test", KEYCLOAK_ISSUER="https://example.com/realms/test"),
        ]
        with tempfile.TemporaryDirectory() as td:
            pathlib.Path(td, "start.sh").write_text("printf 'upstream started\\n'\n")
            for values in cases:
                with self.subTest(provider=list(values)[0]):
                    result = subprocess.run(["sh", "-c", COMMAND], cwd=td, env=env | values,
                                            capture_output=True, text=True, check=True, timeout=3)
                    self.assertEqual(result.stdout.strip(), "upstream started")


if __name__ == "__main__":
    unittest.main(verbosity=2)
