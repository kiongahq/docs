"""Development guidance must leave a working path for release users."""

from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parents[1] / "docs"


@pytest.mark.parametrize(("page", "section", "release", "capability"), [
    ("getting-started/installation", "Step 4: Verify your first prediction", "deploy v0.2.3", "first-model"),
    ("getting-started/quickstart", "Step 3: Train a model with a pipeline", "pipeline-runner v0.2.0", "model_id"),
    ("guides/models-serving", "Deploy a model to a live endpoint", "Platform v0.2.6", "canary_split"),
    ("guides/access-control", "Limit individual resource actions", "Platform v0.2.6", "model:Predict"),
    ("guides/models-serving", "Avoid training-serving skew", "mlflow==3.17.2", "mlflow==3.18.0"),
])
def test_preview_names_affected_release_before_new_capability(page, section, release, capability):
    text = (DOCS / f"{page}.md").read_text()
    body = text.split(f" {section}\n", 1)[1].split("\n## ", 1)[0]
    assert release in body and "Development preview" in body
    assert body.index(release) < body.index(capability)


def test_offline_policy_has_an_upgrade_warning():
    page = (DOCS / "operations/production-operations.md").read_text()
    section = page.split("### Check the Kubernetes pipeline boundary", 1)[1].split("\n## ", 1)[0]
    for detail in ("deploy v0.2.3", "pipelineExecutor.kubernetes", "networkPolicy.enabled",
                   "externalEgress", "UDP and TCP port 53", "ingress at each destination"):
        assert detail in section
