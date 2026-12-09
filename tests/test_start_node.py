import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from umbrel import rendered_compose


COOKIE_PASSWORD = "9f2c" * 16
PAYOUT = "tb1qexamplepayoutaddress000000000000000000"
OWNER = "tp2pool1exampleshareowneraddress0000000000000000000000000"
SETTINGS = {
    "url": "stratum+tcp://umbrel.local:3334",
    "username": PAYOUT + ".office",
    "password": "x",
    "bitcoin_payout_address": PAYOUT,
    "share_owner_address": OWNER,
    "share_owner_bitcoin_encoding": "tb1pexampletaprootencoding",
    "genesis_hash": "00" * 32,
}
STUB = """#!/bin/sh
for name in P2POOL_BITCOINRPC__USERNAME P2POOL_BITCOINRPC__PASSWORD P2POOL_STRATUM__BOOTSTRAP_ADDRESS \
  P2POOL_STRATUM__SOLO_ADDRESS P2POOL_STRATUM__MINER_ADDRESS; do
  eval "echo $name=\\$$name" >> /out/env
done
echo "args=$*" >> /out/env
"""


class StartNodeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compose = rendered_compose("p2pool-lab-p2poolv2")
        cls.node = compose["services"]["node"]
        # "compose config" prints $ as $$; the file Compose puts in the container has a single $.
        cls.script = compose["configs"]["start-node"]["content"].replace("$$", "$")
        cls.image = cls.node["image"]

    def run_script(self, cookie, settings_text):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            (work / "out").mkdir()
            (work / "start-node").write_text(self.script, newline="\n")
            (work / "p2poolv2").write_text(STUB, newline="\n")
            mounts = ["-v", f"{work / 'start-node'}:/usr/local/bin/start-node:ro",
                      "-v", f"{work / 'p2poolv2'}:/usr/local/bin/p2poolv2:ro",
                      "-v", f"{work / 'out'}:/out"]
            if cookie is not None:
                (work / "rpc.cookie").write_bytes(cookie.encode())
                mounts += ["-v", f"{work / 'rpc.cookie'}:/lab/rpc.cookie:ro"]
            if settings_text is not None:
                (work / "miner-settings.json").write_bytes(settings_text.encode())
                mounts += ["-v", f"{work / 'miner-settings.json'}:/lab/miner-settings.json:ro"]
            result = subprocess.run(
                ["docker", "run", "--rm", "--user", self.node["user"], "--entrypoint", self.node["entrypoint"][0],
                 *mounts, self.image, *self.node["entrypoint"][1:]],
                capture_output=True, text=True,
            )
            env_file = work / "out" / "env"
            stub_output = env_file.read_text() if env_file.exists() else ""
        return result, dict(line.split("=", 1) for line in stub_output.splitlines() if "=" in line)

    def test_passes_lab_credentials_and_addresses_to_p2poolv2(self):
        cases = {
            "as the lab writes them": ("p2pool:" + COOKIE_PASSWORD, json.dumps(SETTINGS, indent=2) + "\n"),
            "compact json, cookie with CRLF": ("p2pool:" + COOKIE_PASSWORD + "\r\n", json.dumps(SETTINGS)),
        }
        for name, (cookie, settings) in cases.items():
            with self.subTest(name):
                result, env = self.run_script(cookie, settings)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(env, {
                    "P2POOL_BITCOINRPC__USERNAME": "p2pool",
                    "P2POOL_BITCOINRPC__PASSWORD": COOKIE_PASSWORD,
                    "P2POOL_STRATUM__BOOTSTRAP_ADDRESS": PAYOUT,
                    "P2POOL_STRATUM__SOLO_ADDRESS": PAYOUT,
                    "P2POOL_STRATUM__MINER_ADDRESS": OWNER,
                    "args": "",
                })
                self.assertNotIn(COOKIE_PASSWORD, result.stdout + result.stderr)

    def test_refuses_to_start_without_usable_lab_files(self):
        good_cookie = "p2pool:" + COOKIE_PASSWORD
        good_settings = json.dumps(SETTINGS, indent=2)
        without_owner = json.dumps({k: v for k, v in SETTINGS.items() if k != "share_owner_address"}, indent=2)
        cases = {
            "no cookie": (None, good_settings, "cookie"),
            "cookie without a password": ("p2pool" + COOKIE_PASSWORD, good_settings, "cookie"),
            "no miner settings": (good_cookie, None, "miner settings"),
            "no share owner address": (good_cookie, without_owner, "share_owner_address"),
        }
        for name, (cookie, settings, mentions) in cases.items():
            with self.subTest(name):
                result, env = self.run_script(cookie, settings)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(env, {}, "p2poolv2 must not start")
                self.assertIn(mentions, result.stderr)
                self.assertNotIn(COOKIE_PASSWORD, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
