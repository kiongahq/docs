"""Release notices name the release that has a feature once it ships.

Sixty "Available in a later release" notices were still titled that way after
platform v0.2.2, v0.2.3, deploy v0.2.2 and SDK v0.3.3 shipped the features they
describe. scripts/release_notices.py retitles them from releases.json, and this
gate fails while any notice is stale."""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))

import release_notices  # noqa: E402

KNOWN = {"platform": [(0, 2, 1), (0, 2, 2), (0, 2, 3)], "deploy": [(0, 2, 1), (0, 2, 2)],
         "sdk-python": [(0, 3, 2), (0, 3, 3)]}


def test_a_shipped_feature_names_its_first_release():
    assert release_notices.added_in("`x` is not in platform v0.2.1 or earlier.", KNOWN) == "Added in platform v0.2.2"
    assert release_notices.added_in("In platform v0.2.1 and earlier, y.", KNOWN) == "Added in platform v0.2.2"


def test_every_product_named_must_have_shipped():
    body = "A is not in deploy v0.2.1 or earlier, and B is not in platform v0.2.2 or earlier."
    assert release_notices.added_in(body, KNOWN) == "Added in deploy v0.2.2 and platform v0.2.3"
    assert release_notices.added_in("C is not in platform v0.2.3 or earlier.", KNOWN) is None
    both = "D is not in platform v0.2.3 or earlier, and E is not in SDK v0.3.2 or earlier."
    assert release_notices.added_in(both, KNOWN) is None


def test_chart_and_sdk_map_to_their_repositories():
    assert release_notices.added_in("Chart v0.2.1 and earlier lack it.", KNOWN) == "Added in deploy v0.2.2"
    assert release_notices.added_in("Not in SDK v0.3.2 or earlier.", KNOWN) == "Added in SDK v0.3.3"


def test_open_ended_notices_are_left_for_a_person():
    for body in ("These parts are not in a released version yet.",
                 "Not in platform v0.2.1 or earlier. Until then, use the API.",
                 "Transit messages need a platform release after v0.2.2."):
        assert release_notices.added_in(body, KNOWN) is None, body


def test_notices_are_read_from_admonitions_only():
    text = ('Prose: not in platform v0.2.1 or earlier.\n\n'
            '!!! info "Available in a later release"\n    Not in platform\n    v0.2.1 or earlier.\n\nAfter.\n')
    assert list(release_notices.notices(text)) == [(2, "Not in platform v0.2.1 or earlier.")]


def test_no_notice_is_stale():
    stale = [f"{path.relative_to(REPO)}:{index + 1}: {title}" for path, index, title in release_notices.stale()]
    assert stale == [], "run python scripts/release_notices.py:\n" + "\n".join(stale)


def test_three_products_read_naturally():
    body = "A not in deploy v0.2.0 or earlier, B not in platform v0.2.1 or earlier, C not in SDK v0.3.2 or earlier."
    known = {**KNOWN, "deploy": [(0, 2, 0), (0, 2, 1), (0, 2, 2)]}
    assert release_notices.added_in(body, known) == "Added in deploy v0.2.1, platform v0.2.2 and SDK v0.3.3"


def test_every_shipped_title_matches_its_body():
    wrong = [f"{path.relative_to(REPO)}:{index + 1}: title {title!r}, body implies {expected!r}"
             for path, index, title, expected in release_notices.mismatched()]
    assert wrong == [], "\n".join(wrong)


def test_a_notice_with_a_list_is_read_to_its_end():
    text = ('!!! info "Available in a later release"\n    Parts:\n\n    - **A.** not in deploy v0.2.0\n'
            '      or earlier.\n    - **B.** not in platform v0.2.1 or earlier.\n\nAfter: platform v0.2.2 or earlier.\n')
    [(index, body)] = release_notices.notices(text)
    assert body.endswith("not in platform v0.2.1 or earlier.") and "After" not in body


def test_pipeline_runner_notices_name_its_release():
    """The quickstart's input example ships in a pipeline-runner release, so
    its notice must retitle itself when that release appears."""
    known = {**KNOWN, "pipeline-runner": [(0, 2, 0)]}
    body = "The input example is not in pipeline-runner v0.2.0 or earlier."
    assert release_notices.added_in(body, known) is None
    known["pipeline-runner"].append((0, 2, 1))
    assert release_notices.added_in(body, known) == "Added in pipeline-runner v0.2.1"
    both = body + " Schedules are not in platform v0.2.3 or earlier."
    assert release_notices.added_in(both, known) is None
    known["platform"] = known["platform"] + [(0, 2, 4)]
    assert release_notices.added_in(both, known) == "Added in pipeline-runner v0.2.1 and platform v0.2.4"
