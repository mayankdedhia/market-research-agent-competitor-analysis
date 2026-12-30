"""Offline scoring of synthetic reference cases. No provider clients or tracing."""

from pathlib import Path
from tempfile import TemporaryDirectory

from .service import Research


def precision_at_three(ranked, acceptable):
    """Missing slots and repeated identities receive no credit."""
    if len(acceptable) < 3:
        raise ValueError("Precision requires three acceptable alternatives.")
    return len(set(ranked[:3]) & acceptable) / 3


def score_evidence(profiles, references):
    """Score one expected source per field. None denotes an intentional gap."""
    failures = []
    hits = total = 0
    for name, fields in references.items():
        profile = profiles.get(name, {})
        support = profile.get("support", {})
        for field, expected in fields.items():
            rows = support.get(field, [])
            status = profile.get("status", {}).get(field)
            if expected is None:
                if rows or status != "Missing":
                    failures.append(f"gap/{name}/{field}")
                continue
            total += 1
            matches = [
                all(row.get(k) == v for k, v in expected.items()) for row in rows
            ]
            if any(matches) and (
                status == "Supported" or (field == "Limitations" and status is None)
            ):
                hits += 1
            else:
                failures.append(f"miss/{name}/{field}")
            if not all(matches):
                failures.append(f"unsupported/{name}/{field}")
        for extra in support.keys() - fields.keys():
            if support[extra]:
                failures.append(f"unexpected/{name}/{extra}")
    return hits, total, sorted(failures)


def check_export(selection, profiles, expected_names):
    """Simulate approval only in a disposable synthetic workspace."""
    failures = []
    with TemporaryDirectory() as directory:
        root = Path(directory)
        with Research(root) as service:
            key = service.enqueue_custom(selection, profiles)
            if not service.execute(service.claim()):
                return ["workflow/execution"]
            draft = service.review(key)
            if tuple(row["name"] for row in draft.records) != expected_names:
                failures.append("workflow/selection")
            try:
                service.download(key)
            except ValueError:
                pass
            else:
                return ["workflow/unauthorized-download"]
            if service.saved():
                return ["workflow/unauthorized-write"]
            service.decide(draft, "approve")
        with Research(root) as service:
            if service.approved(key) != draft or len(service.saved()) != 1:
                failures.append("workflow/approval")
            if service.download(key) != draft.markdown.encode():
                failures.append("workflow/export")
    return failures
