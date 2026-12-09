import re
import unittest

from umbrel import ROOT, app_data_dir, rendered_compose


LAB_FILES = {"/home/umbrel/p2pool-lab/state/data/rpc.cookie", "/home/umbrel/p2pool-lab/state/miner-settings.json"}
LAB_PORTS = {8295, 3334, 56886}
UMBREL_RESERVED_PORTS = range(40000, 50000)
P2POOLV2 = ROOT / "p2pool-lab-p2poolv2"


def top_level_fields(path):
    text = path.read_text(encoding="utf-8")
    return {key: value.strip('"') for key, value in re.findall(r"^(\w+): *(.*?) *$", text, re.MULTILINE)}


def apps():
    return sorted(path.parent for path in ROOT.glob("*/umbrel-app.yml"))


def app_services(app):
    services = rendered_compose(app.name)["services"]
    return {name: service for name, service in services.items() if name != "app_proxy"}


class StoreTests(unittest.TestCase):
    def test_app_ids_match_their_folders_and_the_store(self):
        store_id = top_level_fields(ROOT / "umbrel-app-store.yml")["id"]
        self.assertEqual(len(apps()), 2)
        for app in apps():
            with self.subTest(app.name):
                app_id = top_level_fields(app / "umbrel-app.yml")["id"]
                self.assertEqual(app_id, app.name)
                self.assertTrue(app_id.startswith(store_id + "-"), app_id)

    def test_icons_are_served_from_this_repository(self):
        for app in apps():
            with self.subTest(app.name):
                fields = top_level_fields(app / "umbrel-app.yml")
                repository = fields["submission"].removeprefix("https://github.com/")
                self.assertEqual(fields["icon"],
                                 f"https://raw.githubusercontent.com/{repository}/main/{app.name}/icon.svg")
                self.assertTrue((app / "icon.svg").is_file())

    def test_ports_bound_on_the_umbrel_avoid_the_lab_and_each_other(self):
        bound = []
        for app in apps():
            compose_text = (app / "docker-compose.yml").read_text(encoding="utf-8")
            if re.search(r"^  app_proxy:", compose_text, re.MULTILINE):
                bound.append(int(top_level_fields(app / "umbrel-app.yml")["port"]))
            for service in app_services(app).values():
                bound += [int(port["published"]) for port in service.get("ports", [])]
        self.assertEqual(len(bound), len(set(bound)), bound)
        for port in bound:
            with self.subTest(port):
                self.assertNotIn(port, LAB_PORTS)
                self.assertNotIn(port, UMBREL_RESERVED_PORTS)

    def test_images_are_pinned_and_p2poolv2_matches_the_app_version(self):
        for app in apps():
            for name, service in app_services(app).items():
                with self.subTest(f"{app.name} {name}"):
                    self.assertRegex(service["image"], r"^[^@\s]+:[^@\s]+@sha256:[0-9a-f]{64}$")
        version = top_level_fields(P2POOLV2 / "umbrel-app.yml")["version"]
        self.assertIn(f"/p2poolv2:v{version}@", app_services(P2POOLV2)["node"]["image"])

    def test_mounts_are_shipped_app_data_or_read_only_lab_files(self):
        for app in apps():
            for name, service in app_services(app).items():
                for volume in service.get("volumes", []):
                    with self.subTest(f"{app.name} {name} {volume['target']}"):
                        self.assertEqual(volume["type"], "bind")
                        source = volume["source"]
                        if source in LAB_FILES:
                            self.assertTrue(volume.get("read_only"))
                            self.assertIs(volume["bind"].get("create_host_path"), False)
                            continue
                        prefix = app_data_dir(app.name) + "/"
                        self.assertTrue(source.startswith(prefix), source)
                        shipped = app / source.removeprefix(prefix)
                        self.assertTrue(shipped.is_dir() and any(shipped.iterdir()), f"{shipped} is missing or empty")


if __name__ == "__main__":
    unittest.main()
