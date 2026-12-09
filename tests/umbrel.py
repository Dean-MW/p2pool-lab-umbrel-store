import json
import os
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]


def app_data_dir(app_id):
    return f"/app-data/{app_id}"


def rendered_compose(app_id):
    environment = {**os.environ, "APP_DATA_DIR": app_data_dir(app_id), "APP_PASSWORD": "unused"}
    with tempfile.TemporaryDirectory() as directory:
        gateway = Path(directory) / "docker-compose.app_gateway.yml"
        gateway.write_text("services:\n  app_proxy:\n    image: app-proxy-config-only\n")
        output = subprocess.run(
            ["docker", "compose", "--project-name", app_id, "--file", str(gateway),
             "--file", str(ROOT / app_id / "docker-compose.yml"), "config", "--format", "json"],
            capture_output=True, text=True, check=True, env=environment,
        ).stdout
    return json.loads(output)
