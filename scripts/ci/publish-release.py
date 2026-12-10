#!/usr/bin/env python3
"""Update one component of a shared Fedora release without deleting the other."""

import argparse
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
from urllib.parse import urlencode, urlsplit
import uuid


class PublishError(Exception):
    pass


class GitHubError(PublishError):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


class GitHub:
    def __init__(self, server_url):
        self.env = dict(os.environ, GH_HOST=urlsplit(server_url).netloc)

    def request(self, method, endpoint, payload=None, input_file=None):
        command = ["gh", "api", "--include", "--method", method, endpoint]
        command += ["--header", "Accept: application/vnd.github+json"]
        data = None
        if payload is not None:
            command += ["--input", "-"]
            data = json.dumps(payload).encode()
        if input_file is not None:
            command += ["--input", str(input_file)]
            command += ["--header", "Content-Type: application/octet-stream"]
        result = subprocess.run(command, input=data, capture_output=True, env=self.env)
        response = result.stdout.decode().replace("\r\n", "\n")
        headers, _, body = response.partition("\n\n")
        status_match = re.match(r"HTTP/\S+ (\d+)", headers)
        status = int(status_match[1]) if status_match else None
        if result.returncode or status is None or status >= 400:
            detail = result.stderr.decode().strip() or body.strip() or response.strip()
            raise GitHubError(f"GitHub {method} {endpoint} failed: {detail}", status)
        return json.loads(body) if body.strip() else None


def component_asset(component, name):
    if name.startswith((f"ci-upload-{component}-", f"ci-backup-{component}-")):
        return True
    binary_rpm = name.endswith(".rpm") and not name.endswith(".src.rpm")
    if component == "rpm":
        return binary_rpm and not name.startswith("kernel-")
    return (binary_rpm and name.startswith("kernel-")) or (
        name.startswith("boot_") and name.endswith(".img")
    )


def section(body, component):
    start = f"<!-- sheng-ci:{component}:start "
    end = f"<!-- sheng-ci:{component}:end -->"
    pattern = re.compile(re.escape(start) + r"(\{[^\n]*\}) -->.*?" + re.escape(end), re.S)
    matches = list(pattern.finditer(body))
    if start in body and len(matches) != 1:
        raise PublishError(f"Release notes contain an invalid {component} source section")
    if not matches:
        return None, None
    match = matches[0]
    try:
        record = json.loads(match[1])
        int(record["run_id"])
        int(record["run_attempt"])
        if not re.fullmatch(r"[a-fA-F0-9]{40}", record["sha"]):
            raise ValueError("invalid source SHA")
    except (KeyError, ValueError, TypeError) as error:
        raise PublishError(f"Invalid {component} build metadata in release notes") from error
    return record, match


class Publisher:
    def __init__(self, github, repository, sha, run_id, run_attempt, server_url, tag, component):
        self.github = github
        self.base = f"repos/{repository}"
        self.repository = repository
        self.sha = sha
        self.run_id = run_id
        self.run_attempt = run_attempt
        self.server_url = server_url.rstrip("/")
        self.tag = tag
        self.component = component
        self.token = uuid.uuid4().hex
        self.uploads = []
        self.backups = []
        self.tag_attempt = None
        self.body_attempt = None

    def request(self, method, path, payload=None, input_file=None):
        if not path.startswith("https://"):
            path = f"{self.base}/{path}"
        return self.github.request(method, path, payload, input_file)

    def optional(self, path):
        try:
            return self.request("GET", path)
        except GitHubError as error:
            if error.status != 404:
                raise
            return None

    def assets(self, release_id):
        result = []
        page = 1
        while True:
            batch = self.request("GET", f"releases/{release_id}/assets?per_page=100&page={page}")
            result.extend(batch)
            if len(batch) < 100:
                return result
            page += 1

    def find_release(self):
        release = self.optional(f"releases/tags/{self.tag}")
        if release is not None:
            return release
        # The tag endpoint only returns published releases. Reuse a draft
        # left by an interrupted first publication instead of creating another.
        page = 1
        while True:
            batch = self.request("GET", f"releases?per_page=100&page={page}")
            matches = [item for item in batch if item["tag_name"] == self.tag]
            if matches:
                if len(matches) != 1:
                    raise PublishError(f"Multiple draft releases use tag {self.tag}")
                return matches[0]
            if len(batch) < 100:
                return None
            page += 1

    def source_notes(self, body):
        _, match = section(body, self.component)
        record = {"run_id": self.run_id, "run_attempt": self.run_attempt, "sha": self.sha}
        heading = "RPM packages" if self.component == "rpm" else "Kernel and boot images"
        link = f"{self.server_url}/{self.repository}"
        replacement = (
            f"<!-- sheng-ci:{self.component}:start {json.dumps(record, sort_keys=True)} -->\n"
            f"### {heading}\n\n"
            f"- Source: [`{self.sha}`]({link}/commit/{self.sha})\n"
            f"- Build: [run {self.run_id}, attempt {self.run_attempt}]"
            f"({link}/actions/runs/{self.run_id}/attempts/{self.run_attempt})\n"
            f"<!-- sheng-ci:{self.component}:end -->"
        )
        if match:
            return body[:match.start()] + replacement + body[match.end():]
        return body + ("\n\n" if body else "") + replacement + "\n"

    def tag_plan(self):
        ref = self.optional(f"git/ref/tags/{self.tag}")
        if ref is None:
            return "create", None
        original = ref["object"]["sha"]
        target = ref["object"]
        for _ in range(8):
            if target["type"] == "commit":
                break
            if target["type"] != "tag":
                raise PublishError(f"Release tag {self.tag} does not point to a commit")
            target = self.request("GET", f"git/tags/{target['sha']}")["object"]
        else:
            raise PublishError(f"Release tag {self.tag} has too many tag indirections")
        if target["sha"] == self.sha:
            return "keep", original
        comparison = self.request("GET", f"compare/{target['sha']}...{self.sha}")
        if comparison["status"] == "ahead":
            return "update", original
        if comparison["status"] in ("behind", "identical"):
            return "keep", original
        raise PublishError(f"Source {self.sha} diverges from the current {self.tag} tag")

    def update_tag(self):
        action, previous = self.tag_plan()
        if action == "keep":
            return
        self.tag_attempt = (action, previous)
        if action == "create":
            self.request("POST", "git/refs", {"ref": f"refs/tags/{self.tag}", "sha": self.sha})
        else:
            self.request("PATCH", f"git/refs/tags/{self.tag}", {"sha": self.sha, "force": True})

    def rollback(self, release):
        failures = []

        def attempt(operation):
            try:
                operation()
            except Exception as error:
                failures.append(str(error))

        if self.tag_attempt:
            def restore_tag():
                current = self.optional(f"git/ref/tags/{self.tag}")
                if current is None or current["object"]["sha"] != self.sha:
                    return
                action, previous = self.tag_attempt
                if action == "create":
                    self.request("DELETE", f"git/refs/tags/{self.tag}")
                else:
                    self.request("PATCH", f"git/refs/tags/{self.tag}", {"sha": previous, "force": True})
            attempt(restore_tag)
        if self.body_attempt is not None:
            def restore_notes():
                current = self.request("GET", f"releases/{release['id']}")
                if current.get("body", "") == self.body_attempt:
                    self.request("PATCH", f"releases/{release['id']}", {
                        "body": release.get("body") or "", "draft": release["draft"],
                    })
            attempt(restore_notes)
        for asset in reversed(self.uploads):
            def remove_upload(asset=asset):
                try:
                    self.request("DELETE", f"releases/assets/{asset['id']}")
                except GitHubError as error:
                    if error.status != 404:
                        raise
            attempt(remove_upload)
        for asset in reversed(self.backups):
            attempt(lambda asset=asset: self.request(
                "PATCH", f"releases/assets/{asset['id']}", {"name": asset["name"]},
            ))
        return failures

    def publish(self, artifacts):
        files = {}
        for path in sorted(artifacts.rglob("*")):
            if path.is_file() and component_asset(self.component, path.name):
                if path.name.startswith(("ci-upload-", "ci-backup-")):
                    raise PublishError(f"Temporary asset is not a publishable artifact: {path}")
                if path.name in files:
                    raise PublishError(f"Duplicate artifact filename: {path.name}")
                files[path.name] = path
        if not files:
            raise PublishError(f"No {self.component} artifacts found under {artifacts}")

        release = self.find_release()
        if release:
            if release.get("immutable"):
                raise PublishError(f"Release {self.tag} is immutable and cannot be updated")
            body = release.get("body") or ""
            previous, _ = section(body, self.component)
            if previous and (self.run_id, self.run_attempt) <= (
                int(previous["run_id"]), int(previous["run_attempt"])
            ):
                print(f"Skipped {self.component} run {self.run_id}/{self.run_attempt}: "
                      "the release already records this run or a newer run.")
                return False
        else:
            body = ""
        # Validate provenance and ancestry before writing any remote state.
        notes = self.source_notes(body)
        self.tag_plan()
        if release is None:
            version = self.tag.removeprefix("fedora-").removesuffix("-rpm")
            release = self.request("POST", "releases", {
                "tag_name": self.tag, "target_commitish": self.sha,
                "name": f"Fedora {version} RPMs", "body": "", "draft": True,
                "prerelease": version == "rawhide", "make_latest": "false",
            })
        old_assets = self.assets(release["id"])
        old_by_name = {asset["name"]: asset for asset in old_assets}
        upload_url = release["upload_url"].split("{", 1)[0]
        label = f"{self.component}: {self.sha} (run {self.run_id}/{self.run_attempt})"
        try:
            for index, (name, path) in enumerate(files.items()):
                temporary_name = f"ci-upload-{self.component}-{self.token}-{index}"
                uploaded = self.request("POST", upload_url + "?" + urlencode({
                    "name": temporary_name, "label": label,
                }), input_file=path)
                self.uploads.append(uploaded)
                if uploaded.get("state") != "uploaded" or uploaded["size"] != path.stat().st_size:
                    raise PublishError(f"Uploaded artifact failed size/state verification: {name}")

            for index, (name, _) in enumerate(files.items()):
                if name in old_by_name:
                    old = old_by_name[name]
                    self.backups.append(old)
                    self.request("PATCH", f"releases/assets/{old['id']}", {
                        "name": f"ci-backup-{self.component}-{self.token}-{index}",
                    })
                uploaded = self.uploads[index]
                self.request("PATCH", f"releases/assets/{uploaded['id']}", {"name": name, "label": label})

            current = {asset["name"]: asset for asset in self.assets(release["id"])}
            for name, path in files.items():
                asset = current.get(name, {})
                if asset.get("state") != "uploaded" or asset.get("size") != path.stat().st_size:
                    raise PublishError(f"Final artifact failed size/state verification: {name}")

            self.update_tag()
            self.body_attempt = notes
            self.request("PATCH", f"releases/{release['id']}", {
                "body": notes, "draft": False, "make_latest": "false",
            })
        except (Exception, KeyboardInterrupt) as error:
            failures = self.rollback(release)
            detail = f"; rollback also failed: {'; '.join(failures)}" if failures else "; previous assets restored"
            raise PublishError(f"Publishing {self.component} failed: {error}{detail}") from error

        # New assets and provenance are committed. Only this component's old
        # assets are removed; a cleanup failure leaves the new build available.
        for asset in old_assets:
            if component_asset(self.component, asset["name"]):
                try:
                    self.request("DELETE", f"releases/assets/{asset['id']}")
                except GitHubError as error:
                    if error.status != 404:
                        raise PublishError(f"New build is published, but old asset cleanup failed: {error}") from error
        print(f"Updated {self.tag}: {self.component} from {self.sha}, run {self.run_id}/{self.run_attempt}")
        return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True, choices=("fedora-44-rpm", "fedora-45-rpm", "fedora-rawhide-rpm"))
    parser.add_argument("--component", required=True, choices=("rpm", "kernel"))
    parser.add_argument("--artifacts", required=True, type=Path)
    args = parser.parse_args()
    try:
        required = ("GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_SERVER_URL")
        missing = [name for name in required if not os.environ.get(name)]
        if missing:
            raise PublishError("Missing environment variables: " + ", ".join(missing))
        repository, sha, run_id, run_attempt, server_url = (os.environ[name] for name in required)
        if not re.fullmatch(r"[^/\s]+/[^/\s]+", repository):
            raise PublishError("GITHUB_REPOSITORY must identify an owner/repository")
        if not re.fullmatch(r"[a-fA-F0-9]{40}", sha):
            raise PublishError("GITHUB_SHA must be a full commit SHA")
        if not run_id.isdecimal() or not run_attempt.isdecimal() or min(int(run_id), int(run_attempt)) < 1:
            raise PublishError("GITHUB_RUN_ID and GITHUB_RUN_ATTEMPT must be positive integers")
        if urlsplit(server_url).scheme != "https" or not urlsplit(server_url).netloc:
            raise PublishError("GITHUB_SERVER_URL must be an HTTPS URL")
        if not args.artifacts.is_dir():
            raise PublishError(f"Artifact directory does not exist: {args.artifacts}")
        def interrupted(_signal, _frame):
            raise PublishError("Publishing interrupted")

        signal.signal(signal.SIGTERM, interrupted)
        Publisher(GitHub(server_url), repository, sha, int(run_id), int(run_attempt),
                  server_url, args.tag, args.component).publish(args.artifacts)
        return 0
    except (PublishError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
