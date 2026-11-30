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


MERMAID_MAJOR = 12
THEME_WRAPPER = "javascripts/mermaid-theme.js"


def extra_javascript():
    """The extra_javascript entries of mkdocs.yml. The file carries !!python/name
    tags that yaml.safe_load rejects, so read the one top-level list by hand."""
    text = (REPO / "mkdocs.yml").read_text()
    block = re.search(r"^extra_javascript:\n((?:[ \t]+.*\n|\n)*)", text, re.M)
    assert block, "mkdocs.yml has no extra_javascript list"
    entries = []
    for line in block.group(1).splitlines():
        if not line.strip():
            continue
        item = re.fullmatch(r"\s+-\s+(?:path:\s*)?(\S+)\s*", line)
        assert item, f"unexpected extra_javascript line {line!r}"
        entries.append(item.group(1).strip("'\""))
    return entries


def site_mermaid():
    """The one Mermaid bundle the published site loads."""
    scripts = [entry for entry in extra_javascript() if "mermaid" in entry.lower() and entry != THEME_WRAPPER]
    assert len(scripts) == 1, f"expected one Mermaid script in extra_javascript, found {scripts}"
    match = re.fullmatch(r"https://unpkg\.com/mermaid@(\d+\.\d+\.\d+)/dist/mermaid\.min\.js", scripts[0])
    assert match, f"{scripts[0]} must name an exact mermaid version"
    return match.group(1)


def checker_mermaid():
    return json.loads((SCRIPTS / "package.json").read_text())["dependencies"]["mermaid"]


def test_site_and_checker_run_mermaid_12():
    # Mermaid 11 pulled in katex 0.16, open to GHSA-238p-pmpm-9mq7.
    assert version(site_mermaid())[0] == MERMAID_MAJOR
    assert version(checker_mermaid())[0] == MERMAID_MAJOR


def test_the_checker_parses_with_the_release_the_site_renders():
    # A Dependabot bump of scripts/ alone fails here until mkdocs.yml follows.
    assert checker_mermaid() == site_mermaid()


def test_katex_is_past_the_prototype_pollution_advisory():
    lock = json.loads((SCRIPTS / "package-lock.json").read_text())["packages"]
    katex = [entry["version"] for path, entry in lock.items() if path.endswith("node_modules/katex")]
    assert katex, "mermaid should still bring katex"
    for found in katex:
        assert version(found) >= (0, 18, 2), f"katex {found} is open to GHSA-238p-pmpm-9mq7"


def test_the_theme_keeps_the_classic_dagre_rendering():
    # Mermaid 12 defaults to ELK, redux-color and neo; mermaid-theme.js styles
    # the classic dagre output and diagram sources may not set config.
    theme = (REPO / "docs/javascripts/mermaid-theme.js").read_text()
    defaults = re.search(r"initialize\(Object\.assign\(\{([^}]*)\}, config,", theme)
    assert defaults, "mermaid-theme.js must default the config before Material's"
    pairs = dict(re.findall(r'(\w+):\s*"([^"]*)"', defaults.group(1)))
    assert pairs == {"layout": "dagre", "theme": "default", "look": "classic"}
