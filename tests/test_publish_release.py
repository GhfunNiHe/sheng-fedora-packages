import copy
import importlib.util
from pathlib import Path
import tempfile
import unittest
from urllib.parse import parse_qs, urlsplit


MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts/ci/publish-release.py"
SPEC = importlib.util.spec_from_file_location("publish_release", MODULE_PATH)
publish = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(publish)

OLD_SHA = "1" * 40
NEW_SHA = "2" * 40


class FakeGitHub:
    """A release/asset boundary with the same unique-name rule as GitHub."""

    def __init__(self):
        self.release = {
            "id": 1, "draft": False, "immutable": False,
            "tag_name": "fedora-44-rpm",
            "body": "Installation notes written by a maintainer.\n",
            "upload_url": "https://uploads.github.com/repos/test/repo/releases/1/assets{?name,label}",
        }
        self.ref = {"object": {"sha": OLD_SHA, "type": "commit"}}
        self.assets = {}
        self.next_id = 1
        self.writes = []
        self.comparison = "ahead"
        self.fail_rename = None
        self.fail_upload_number = None
        self.fail_notes = False
        self.upload_count = 0

    def add_asset(self, name, content=b"old"):
        asset_id = self.next_id
        self.next_id += 1
        self.assets[asset_id] = {
            "id": asset_id, "name": name, "size": len(content),
            "state": "uploaded", "content": content,
        }
        return asset_id

    def request(self, method, endpoint, payload=None, input_file=None):
        if method != "GET":
            self.writes.append((method, endpoint, payload))
        if endpoint.startswith("https://uploads.github.com/"):
            self.upload_count += 1
            if self.upload_count == self.fail_upload_number:
                raise publish.GitHubError("Upload failed", 500)
            query = parse_qs(urlsplit(endpoint).query)
            asset_id = self.add_asset(query["name"][0], input_file.read_bytes())
            result = self.assets[asset_id]
            result["label"] = query["label"][0]
        else:
            path = endpoint.removeprefix("repos/test/repo/")
            if method == "GET" and path == "releases/tags/fedora-44-rpm":
                if self.release is None or self.release["draft"]:
                    raise publish.GitHubError("Not found", 404)
                result = self.release
            elif method == "GET" and path.startswith("releases?per_page=100&page="):
                result = [self.release] if self.release else []
            elif method == "GET" and path == "releases/1":
                result = self.release
            elif method == "POST" and path == "releases":
                self.release = {"id": 1, "immutable": False, **payload,
                                "upload_url": "https://uploads.github.com/repos/test/repo/releases/1/assets{?name,label}"}
                result = self.release
            elif method == "GET" and path.startswith("releases/1/assets?"):
                query = parse_qs(urlsplit(path).query)
                offset = (int(query["page"][0]) - 1) * 100
                result = list(self.assets.values())[offset:offset + 100]
            elif path.startswith("releases/assets/"):
                asset_id = int(path.rsplit("/", 1)[1])
                if asset_id not in self.assets:
                    raise publish.GitHubError("Not found", 404)
                if method == "DELETE":
                    del self.assets[asset_id]
                    return None
                if payload["name"] == self.fail_rename:
                    self.fail_rename = None
                    raise publish.GitHubError("Rename failed", 500)
                if any(asset["id"] != asset_id and asset["name"] == payload["name"]
                       for asset in self.assets.values()):
                    raise publish.GitHubError("Asset name already exists", 422)
                self.assets[asset_id].update(payload)
                result = self.assets[asset_id]
            elif method == "PATCH" and path == "releases/1":
                if self.fail_notes:
                    self.fail_notes = False
                    raise publish.GitHubError("Updating release notes failed", 500)
                self.release.update(payload)
                result = self.release
            elif method == "GET" and path == "git/ref/tags/fedora-44-rpm":
                if self.ref is None:
                    raise publish.GitHubError("Not found", 404)
                result = self.ref
            elif method == "GET" and path.startswith("compare/"):
                result = {"status": self.comparison}
            elif method == "POST" and path == "git/refs":
                self.ref = {"object": {"sha": payload["sha"], "type": "commit"}}
                result = self.ref
            elif method == "PATCH" and path == "git/refs/tags/fedora-44-rpm":
                self.ref = {"object": {"sha": payload["sha"], "type": "commit"}}
                result = self.ref
            elif method == "DELETE" and path == "git/refs/tags/fedora-44-rpm":
                self.ref = None
                return None
            else:
                raise AssertionError((method, endpoint, payload))
        return copy.deepcopy(result)


class PublishTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.artifacts = Path(self.temporary.name)
        self.github = FakeGitHub()

    def publisher(self, component="rpm", run_id=100, attempt=1):
        return publish.Publisher(self.github, "test/repo", NEW_SHA, run_id, attempt,
                                 "https://github.com", "fedora-44-rpm", component)

    def artifact(self, name, content=b"new"):
        (self.artifacts / name).write_bytes(content)

    def names(self):
        return {asset["name"] for asset in self.github.assets.values()}

    def test_rpm_refresh_preserves_kernel_and_human_notes(self):
        self.github.add_asset("package-1.fc44.aarch64.rpm")
        kernel = self.github.add_asset("kernel-sm8550-7.fc44.aarch64.rpm")
        boot = self.github.add_asset("boot_sheng_dualboot.img")
        self.github.add_asset("instructions.txt")
        other_notes = self.publisher("kernel", run_id=50).source_notes("")
        self.github.release["body"] += other_notes
        self.artifact("package-2.fc44.aarch64.rpm")
        self.publisher().publish(self.artifacts)
        self.assertEqual(self.names(), {
            "package-2.fc44.aarch64.rpm", "kernel-sm8550-7.fc44.aarch64.rpm",
            "boot_sheng_dualboot.img", "instructions.txt",
        })
        self.assertEqual(self.github.assets[kernel]["content"], b"old")
        self.assertEqual(self.github.assets[boot]["content"], b"old")
        self.assertTrue(self.github.release["body"].startswith("Installation notes written by a maintainer.\n"))
        self.assertIn(other_notes.strip(), self.github.release["body"])

    def test_kernel_refresh_preserves_packages(self):
        package = self.github.add_asset("package-1.fc44.aarch64.rpm")
        self.github.add_asset("kernel-sm8550-7.fc44.aarch64.rpm")
        self.github.add_asset("boot_sheng_dualboot.img")
        self.artifact("kernel-sm8550-8.fc44.aarch64.rpm")
        self.artifact("boot_sheng_dualboot.img", b"new image")
        self.publisher("kernel").publish(self.artifacts)
        self.assertEqual(self.names(), {
            "package-1.fc44.aarch64.rpm", "kernel-sm8550-8.fc44.aarch64.rpm",
            "boot_sheng_dualboot.img",
        })
        self.assertEqual(self.github.assets[package]["content"], b"old")

    def test_old_run_does_not_write(self):
        self.github.release["body"] = self.publisher(run_id=200).source_notes("Human notes")
        self.artifact("package-2.fc44.aarch64.rpm")
        self.assertFalse(self.publisher(run_id=100).publish(self.artifacts))
        self.assertEqual(self.github.writes, [])

    def test_same_run_new_attempt_is_allowed(self):
        self.github.release["body"] = self.publisher(attempt=1).source_notes("")
        self.artifact("package-2.fc44.aarch64.rpm")
        self.assertTrue(self.publisher(attempt=2).publish(self.artifacts))
        record, _ = publish.section(self.github.release["body"], "rpm")
        self.assertEqual(record["run_attempt"], 2)

    def test_failed_same_name_swap_restores_original_asset(self):
        name = "package-1.fc44.aarch64.rpm"
        original = self.github.add_asset(name, b"working package")
        initial_notes = self.github.release["body"]
        self.artifact(name)
        self.github.fail_rename = name
        with self.assertRaisesRegex(publish.PublishError, "previous assets restored"):
            self.publisher().publish(self.artifacts)
        self.assertEqual(self.names(), {name})
        self.assertEqual(self.github.assets[original]["content"], b"working package")
        self.assertEqual(self.github.release["body"], initial_notes)
        self.assertEqual(self.github.ref["object"]["sha"], OLD_SHA)

    def test_upload_failure_keeps_previous_packages(self):
        original = self.github.add_asset("package-1.fc44.aarch64.rpm")
        self.artifact("package-2.fc44.aarch64.rpm")
        self.artifact("second-1.fc44.aarch64.rpm")
        self.github.fail_upload_number = 2
        with self.assertRaises(publish.PublishError):
            self.publisher().publish(self.artifacts)
        self.assertEqual(set(self.github.assets), {original})

    def test_metadata_failure_restores_tag_and_same_name_asset(self):
        name = "package-1.fc44.aarch64.rpm"
        original = self.github.add_asset(name, b"working package")
        self.artifact(name)
        self.github.fail_notes = True
        with self.assertRaises(publish.PublishError):
            self.publisher().publish(self.artifacts)
        self.assertEqual(self.names(), {name})
        self.assertEqual(self.github.assets[original]["content"], b"working package")
        self.assertEqual(self.github.ref["object"]["sha"], OLD_SHA)

    def test_slow_component_does_not_move_tag_backwards(self):
        self.github.comparison = "behind"
        self.artifact("kernel-sm8550-7.fc44.aarch64.rpm")
        self.publisher("kernel").publish(self.artifacts)
        self.assertEqual(self.github.ref["object"]["sha"], OLD_SHA)
        record, _ = publish.section(self.github.release["body"], "kernel")
        self.assertEqual(record["sha"], NEW_SHA)

    def test_first_publish_creates_fixed_release_and_tag(self):
        self.github.release = None
        self.github.ref = None
        self.artifact("package-1.fc44.aarch64.rpm")
        self.publisher().publish(self.artifacts)
        self.assertFalse(self.github.release["draft"])
        self.assertEqual(self.github.release["tag_name"], "fedora-44-rpm")
        self.assertEqual(self.github.ref["object"]["sha"], NEW_SHA)

    def test_create_and_refresh_never_mark_release_latest(self):
        self.artifact("package-1.fc44.aarch64.rpm")
        for existing in (True, False):
            with self.subTest(existing=existing):
                self.github = FakeGitHub()
                if existing:
                    self.github.release["make_latest"] = "true"
                else:
                    self.github.release = None
                    self.github.ref = None
                self.publisher().publish(self.artifacts)
                release_writes = [payload for method, endpoint, payload in self.github.writes
                                  if method in ("POST", "PATCH") and endpoint in
                                  ("repos/test/repo/releases", "repos/test/repo/releases/1")]
                self.assertTrue(release_writes)
                self.assertTrue(all(payload.get("make_latest") == "false"
                                    for payload in release_writes))
                self.assertEqual(self.github.release["make_latest"], "false")

    def test_immutable_release_is_untouched(self):
        self.github.release["immutable"] = True
        self.artifact("package-1.fc44.aarch64.rpm")
        with self.assertRaisesRegex(publish.PublishError, "immutable"):
            self.publisher().publish(self.artifacts)
        self.assertEqual(self.github.writes, [])

    def test_retry_reuses_draft_from_interrupted_first_publish(self):
        self.github.release["draft"] = True
        self.github.ref = None
        self.artifact("package-1.fc44.aarch64.rpm")
        self.publisher().publish(self.artifacts)
        self.assertFalse(self.github.release["draft"])
        self.assertFalse(any(method == "POST" and endpoint.endswith("/releases")
                             for method, endpoint, _ in self.github.writes))


if __name__ == "__main__":
    unittest.main()
