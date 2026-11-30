"""The secrets management pages stay true to the deploy and platform code.

The pages under docs/operations/secrets, the secrets concept and the secrets
reference describe OpenBao as Kionga bundles it. These tests hold them to the
code they describe:

- the pinned versions match deploy/helm/prerequisites/versions.env;
- the Compose KV layout matches COMPOSE_SECRETS in deploy/scripts/openbao_agent.py,
  and the single-server layout matches KV_PATHS in deploy/vm/up.py;
- the Kubernetes layout names every path the bootstrap's policies grant;
- every documented openbao-bootstrap.sh command and option, and every
  install.sh --skip name, exists in the scripts;
- the gateway key provider variables match platform's keyring;
- features that are not in a release yet are marked as such on every page that
  uses them, and statements that must never be published do not appear.

The comparisons with code read the sibling checkouts (KIONGA_SRC, as in CI) and
skip when they are absent; the last two need nothing but this repository."""

import ast
import os
import re
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parent.parent
DOCS = REPO / "docs"
REFERENCE = DOCS / "reference" / "secrets.md"
KUBERNETES_PAGE = DOCS / "operations" / "secrets" / "kubernetes.md"
LATER = '!!! info "Available in a later release"'
# A shipped notice names the release: !!! info "Added in deploy v0.2.2".
RELEASE_NOTICE = re.compile(r'!!! info "(?:Available in a later release|Added in [^"]+)"')


def sibling(relative):
    root = os.environ.get("KIONGA_SRC")
    path = (Path(root) if root else REPO.parent) / relative
    if not path.is_file():
        pytest.skip(f"{relative} not found; set KIONGA_SRC to the sibling checkouts")
    return path.read_text()


def section(text, heading):
    """The Markdown section that starts with `heading`, up to the next heading of that level."""
    level = heading.split(" ", 1)[0]
    start = text.index(heading + "\n")
    rest = text[start + len(heading):]
    end = re.search(rf"^{level} ", rest, re.M)
    return rest[: end.start()] if end else rest


def table_rows(text):
    """Cells of every Markdown table row in text, header and separator rows excluded."""
    rows = []
    for line in text.splitlines():
        if not line.startswith("|") or re.match(r"^\|[\s:|-]+\|$", line):
            continue
        rows.append([cell.strip() for cell in line.strip("|").split("|")])
    return rows[1:] if rows else rows


def code_names(cell):
    return re.findall(r"`([^`]+)`", cell)


def pages():
    return sorted(p for p in DOCS.rglob("*.md") if p.name != "changelog.md")


# --------------------------------------------------------------------------
# Compared with the code.
# --------------------------------------------------------------------------

def test_pinned_versions_match_the_prerequisites():
    pins = dict(re.findall(r"^([A-Z_]+)=(\S+)", sibling("deploy/helm/prerequisites/versions.env"), re.M))
    table = section(KUBERNETES_PAGE.read_text(), "# Install and bootstrap OpenBao on Kubernetes")
    rows = {row[0]: row[1] for row in table_rows(table) if len(row) >= 2}
    assert f"`{pins['OPENBAO_VERSION']}`" in rows["OpenBao"]
    assert f"`{pins['OPENBAO_CHART_VERSION']}`" in rows["OpenBao"]
    assert f"`{pins['EXTERNAL_SECRETS_VERSION']}`" in rows["External Secrets Operator"]
    assert f"`{pins['RELOADER_CHART_VERSION']}`" in rows["Reloader"]


def compose_secrets():
    tree = ast.parse(sibling("deploy/scripts/openbao_agent.py"))
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "ComposeSecret":
            path, key = (arg.value for arg in node.args[:2])
            found.add((path, key))
    assert found, "COMPOSE_SECRETS not found in openbao_agent.py"
    return found


def test_compose_layout_matches_the_agent_table():
    rows = table_rows(section(REFERENCE.read_text(), "## Compose KV layout"))
    documented = {(code_names(row[0])[0], code_names(row[1])[0]) for row in rows}
    assert documented == compose_secrets()


def assigned_dict(source, name):
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f"{name} not found")


def test_single_server_layout_matches_the_installer():
    source = sibling("deploy/vm/up.py")
    kv_paths = assigned_dict(source, "KV_PATHS")
    reference_path = assigned_dict(source, "REFERENCE_KV_PATH")
    rows = {code_names(row[0])[0]: code_names(row[1]) for row in
            table_rows(section(REFERENCE.read_text(), "## Single-server KV layout"))}
    expected = {}
    for key, path in kv_paths.items():
        expected.setdefault(path, set()).add(key)
    assert set(rows) == {*expected, reference_path}
    for path, keys in expected.items():
        assert set(rows[path]) == keys, f"kionga/{path}: documented {sorted(rows[path])}, code {sorted(keys)}"


def bootstrap_array(source, name):
    match = re.search(rf"^{name}=\(([^)]*)\)", source, re.M)
    assert match, f"{name} not found in openbao-bootstrap.sh"
    return [item.strip('"') for item in match.group(1).split()]


def test_kubernetes_layout_names_every_policy_path():
    source = sibling("deploy/scripts/openbao-bootstrap.sh")
    rows = table_rows(section(REFERENCE.read_text(), "## Kubernetes KV layout"))
    documented = {name for row in rows for name in code_names(row[0])}
    granted = {path.replace("*", "<name>") for path in
               bootstrap_array(source, "platform_paths") + bootstrap_array(source, "workspace_paths")}
    assert documented == granted, f"documented only: {sorted(documented - granted)}, granted only: {sorted(granted - documented)}"


def documented_bootstrap_calls():
    """(page, command, options) for every openbao-bootstrap.sh call in code."""
    calls = []
    for page in pages():
        text = page.read_text().replace("\\\n", " ")
        for line in text.splitlines():
            for match in re.finditer(r"openbao-bootstrap\.sh\s+([a-z-]+)([^`|]*)", line):
                calls.append((page.relative_to(DOCS).as_posix(), match.group(1),
                              re.findall(r"(?<![\w-])(--[a-z][a-z-]*)", match.group(2))))
    return calls


def bootstrap_commands(source):
    """The commands the script accepts, from its argument check near the top:
    `  all|init|unseal|...) ;;`. The dispatcher at the end spreads `all` over
    several lines, so it is not the place to read them from."""
    match = re.search(r"^  (all\|[a-z|-]+)\) ;;$", source, re.M)
    assert match, "the command list was not found in openbao-bootstrap.sh"
    commands = set(match.group(1).split("|"))
    assert {"all", "init", "unseal", "seed", "status"} <= commands
    return commands


def test_documented_bootstrap_commands_and_options_exist():
    source = sibling("deploy/scripts/openbao-bootstrap.sh")
    commands = bootstrap_commands(source)
    options = set(re.findall(r"^    (--[a-z-]+)\)", source, re.M))
    calls = documented_bootstrap_calls()
    assert calls
    for page, command, flags in calls:
        assert command in commands, f"{page}: openbao-bootstrap.sh has no command {command}"
        for flag in flags:
            assert flag in options, f"{page}: openbao-bootstrap.sh has no option {flag}"


def test_compose_bootstrap_writes_the_agent_login():
    """On Compose, `all` and `configure` create the AppRole role, but the Agent
    can log in only when --approle-dir writes its role-id and secret-id files."""
    calls = [(page, flags) for page, command, flags in documented_bootstrap_calls()
             if command in ("all", "configure") and "--compose" in flags]
    assert calls, "no Compose bootstrap call is documented"
    for page, flags in calls:
        assert "--approle-dir" in flags, f"{page}: a Compose bootstrap call without --approle-dir"


def test_reference_lists_every_bootstrap_command():
    source = sibling("deploy/scripts/openbao-bootstrap.sh")
    commands = bootstrap_commands(source)
    rows = table_rows(section(REFERENCE.read_text(), "## Bootstrap commands"))
    documented = {code_names(row[0])[0] for row in rows if row and row[0].startswith("`") and not row[0].startswith("`--")}
    assert commands <= documented


def test_documented_skip_names_exist():
    source = sibling("deploy/helm/prerequisites/install.sh")
    match = re.search(r'case "\$name" in ([a-z|-]+)\) ;;', source)
    assert match, "the --skip names were not found in install.sh"
    names = set(match.group(1).split("|"))
    assert {"openbao", "external-secrets", "reloader"} <= names
    text = KUBERNETES_PAGE.read_text()
    listed = re.search(r"`--skip NAME` leaves out a component you already run \(([^)]*)\)", text.replace("\n    ", " "))
    assert listed, "the --skip list is missing from the Kubernetes page"
    assert set(code_names(listed.group(1))) == names


def test_gateway_variables_match_the_keyring():
    variables = set(re.findall(r'= "((?:KIONGA|OPENBAO)_[A-Z_]+)"', sibling("platform/go/internal/keyring/env.go")))
    assert "OPENBAO_ADDR" in variables
    rows = table_rows(section(REFERENCE.read_text(), "## Gateway key provider variables"))
    documented = {code_names(row[0])[0] for row in rows}
    assert variables <= documented
    assert {v for v in documented if v.startswith("OPENBAO_")} <= variables


def rewrap_flags(source):
    """Names registered by gateway's rewrap FlagSet."""
    return set(re.findall(
        r'flags\.(?:BoolVar|StringVar|IntVar|Int64Var)\(&cfg\.\w+, "([a-z-]+)"',
        source,
    ))


def documented_rewrap_flags():
    rewrap = section(REFERENCE.read_text(), "## Credential rewrap")
    usage = re.search(r"```text\n(.*?)```", rewrap, re.S)
    assert usage, "the gateway rewrap usage is missing"
    usage_flags = set(re.findall(r"--([a-z-]+)", usage.group(1)))
    rows = table_rows(rewrap)
    table_flags = {code_names(row[0])[0].split()[0].removeprefix("--") for row in rows
                   if row and row[0].startswith("`--")}
    return usage_flags, table_flags


def test_documented_rewrap_flags_match_the_gateway_flag_set():
    defined = rewrap_flags(sibling("platform/go/cmd/gateway/rewrap.go"))
    usage_flags, table_flags = documented_rewrap_flags()
    assert usage_flags == defined
    assert table_flags == defined


def credential_rewrap_values():
    values = yaml.safe_load(sibling("deploy/helm/kionga/values.yaml"))["credentialRewrap"]
    leaves = {}

    def visit(value, path=()):
        if isinstance(value, dict):
            for key, child in value.items():
                visit(child, (*path, key))
        else:
            leaves["credentialRewrap." + ".".join(path)] = value

    visit(values)
    return leaves


def documented_credential_rewrap_values():
    rows = table_rows(section(REFERENCE.read_text(), "### Credential rewrap values"))
    documented = {}
    for row in rows:
        if len(row) >= 2 and row[0].startswith("`credentialRewrap."):
            name = code_names(row[0])[0]
            default = row[1].replace("`", "")
            if default.startswith("*(empty"):
                default = ""
            else:
                default = default.split(" (", 1)[0]
            documented[name] = default
    return documented


def test_documented_credential_rewrap_values_match_values_yaml():
    values = {name: str(value).lower() if isinstance(value, bool) else str(value)
              for name, value in credential_rewrap_values().items()}
    documented = documented_credential_rewrap_values()
    assert documented.keys() == values.keys()
    assert documented == values


def test_snapshot_restore_bootstrap_commands_and_options_exist():
    source = sibling("deploy/scripts/openbao-bootstrap.sh")
    assert {"snapshot", "restore"} <= bootstrap_commands(source)
    options = set(re.findall(r"^    (--[a-z-]+)\)", source, re.M))
    assert {"--snapshot-file", "--confirm-restore", "--from-other-cluster"} <= options
    calls = {(command, tuple(flags)) for _, command, flags in documented_bootstrap_calls()}
    assert ("snapshot", ("--kube-context", "--snapshot-file")) in calls
    assert ("restore", ("--kube-context", "--snapshot-file", "--confirm-restore")) in calls


def test_documented_rewrap_limits_match_the_protocol_defaults():
    source = sibling("platform/go/internal/credentialrewrap/rewrap.go")
    rows = {code_names(row[0])[0].split()[0]: row[1] for row in
            table_rows(section(REFERENCE.read_text(), "## Credential rewrap"))
            if row and row[0].startswith("`--")}
    max_rows = int(re.search(r"defaultMaxRows\s+=\s+([0-9_]+)", source).group(1).replace("_", ""))
    shift = re.search(r"defaultMaxBytes\s+=\s+([0-9_]+)\s*<<\s*([0-9_]+)", source)
    max_bytes = int(shift.group(1).replace("_", "")) << int(shift.group(2).replace("_", ""))
    assert f"`{max_rows}`" in rows["--max-rows"]
    assert f"`{max_bytes}`" in rows["--max-bytes"]


def shell_blocks(text):
    """The bodies of fenced bash/sh/shell/console blocks, fences matched line by
    line so an indented or other-language block never shifts the pairing."""
    blocks, body, lang = [], None, None
    for line in text.splitlines():
        fence = re.match(r"\s*```(\w*)\s*$", line)
        if fence and body is None:
            body, lang = [], fence.group(1)
        elif fence and re.match(r"\s*```\s*$", line):
            if lang in ("bash", "sh", "shell", "console"):
                blocks.append("\n".join(body))
            body = None
        elif body is not None:
            body.append(line.strip())
    return blocks


def test_secret_pages_do_not_recommend_unsafe_snapshot_or_rewrap_execution():
    """No command block runs rewrap with kubectl exec in the gateway pod (its
    files die with the pod) or moves a snapshot through docker or compose exec
    and the container's /tmp; the prose may only warn against them."""
    secret_pages = [page for page in pages()
                    if "secrets" in page.parts or page.stem in ("secrets", "secrets-management")]
    assert REFERENCE in secret_pages
    for page in secret_pages:
        text = page.read_text()
        commands = "\n".join(shell_blocks(text)).replace("\\\n", " ")
        for line in commands.splitlines():
            assert not (re.search(r"\bkubectl\b.*\bexec\b", line) and re.search(r"\brewrap\b", line)), (page, line)
            assert not (re.search(r"\b(?:docker|compose)\b.*\bexec\b", line)
                        and re.search(r"raft snapshot (?:save|restore)", line)), (page, line)
        assert not re.search(r"snapshot.{0,80}(?:through|via).{0,40}docker exec", text, re.I | re.S), page


# --------------------------------------------------------------------------
# This repository only.
# --------------------------------------------------------------------------

# Any mention of OpenBao: no published deploy or platform release includes it yet.
UNRELEASED = ("OpenBao", "openbao", "KIONGA_KEY_PROVIDER", "rewrap")


@pytest.mark.parametrize("page", pages(), ids=lambda p: p.relative_to(DOCS).as_posix())
def test_release_dependent_features_are_marked(page):
    """A page that uses the OpenBao features says which release has them."""
    text = page.read_text()
    used = [token for token in UNRELEASED if token in text]
    if not used:
        return
    assert RELEASE_NOTICE.search(text), f"uses {used} without a release notice"


NEVER_PUBLISHED = (
    "sys/generate-root",  # OpenBao 2.7.3 uses sys/generate-root-token; and root generation is not documented publicly
    "{.data}",  # printing Secret values
    "s3ExpireDays",
    "audit device",
    "vault-auth",
)


@pytest.mark.parametrize("page", pages(), ids=lambda p: p.relative_to(DOCS).as_posix())
def test_no_statement_that_must_not_be_published(page):
    text = page.read_text()
    for phrase in NEVER_PUBLISHED:
        assert phrase not in text, f"{phrase!r} must not appear in the public documentation"


LITERAL_CREDENTIAL = re.compile(r"""(?:printf|echo)[^|>]*['"][a-z]+://[^'"\s]*:[^'"\s]*@""")


@pytest.mark.parametrize("page", pages(), ids=lambda p: p.relative_to(DOCS).as_posix())
def test_secret_pages_never_put_a_credential_on_a_command_line(page):
    if "openbao" not in page.read_text().lower():
        return
    for number, line in enumerate(page.read_text().splitlines(), start=1):
        assert not LITERAL_CREDENTIAL.search(line), f"line {number} types a credential into a command"


def test_hashicorp_vault_is_named_only_to_explain_the_license():
    for page in pages():
        if "HashiCorp Vault" in page.read_text():
            assert page.relative_to(DOCS).as_posix() == "concepts/secrets-management.md", page
