"""The diagram check installs exactly the locked packages.

scripts/package.json named only mermaid and jsdom, and CI ran `npm install`
with no lockfile, so every transitive package floated and mermaid 11.4.1 kept
nine open advisories. The lockfile is committed and both CI and `make` install
from it with `npm ci`, running no install scripts."""

import json
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "scripts"
INSTALL = "npm ci --prefix scripts --ignore-scripts"


def version(text):
    return tuple(int(part) for part in re.match(r"(\d+)\.(\d+)\.(\d+)", text).groups())


def test_the_lockfile_is_committed_and_matches_the_manifest():
    manifest = json.loads((SCRIPTS / "package.json").read_text())["dependencies"]
    lock = json.loads((SCRIPTS / "package-lock.json").read_text())
    assert lock["packages"][""]["dependencies"] == manifest
    for name, pinned in manifest.items():
        assert re.fullmatch(r"\d+\.\d+\.\d+", pinned), f"{name} must be an exact version"
        assert lock["packages"][f"node_modules/{name}"]["version"] == pinned
    assert "package-lock.json" not in (REPO / ".gitignore").read_text()
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", "scripts/package-lock.json"],
                             cwd=REPO, capture_output=True, text=True)
    assert tracked.returncode == 0, "scripts/package-lock.json must be committed"


def test_mermaid_is_past_the_advisories():
    # 11.16.1 is the first version without the advisories open against 11.4.1.
    pinned = json.loads((SCRIPTS / "package.json").read_text())["dependencies"]["mermaid"]
    assert version(pinned) >= (11, 16, 1)


def test_ci_and_make_install_from_the_lockfile():
    workflow = (REPO / ".github/workflows/pages.yml").read_text()
    makefile = (REPO / "Makefile").read_text()
    for text in (workflow, makefile):
        assert INSTALL in text
        assert "npm install --prefix scripts" not in text


def test_the_checker_matches_the_site_mermaid_major():
    site = re.search(r"mermaid@(\d+\.\d+\.\d+)", (REPO / "mkdocs.yml").read_text()).group(1)
    pinned = json.loads((SCRIPTS / "package.json").read_text())["dependencies"]["mermaid"]
    assert version(pinned)[0] == version(site)[0]
