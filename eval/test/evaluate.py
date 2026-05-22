"""Held-out test-slice evaluator for EO scheduling certificate artifacts.

This evaluator mirrors eval/train/evaluate.py but aggregates the complementary
held-out order records and writes scores_test.json. It reads scores_train.json
when present so the test report covers the same method keys as the train report.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from statistics import median
from typing import Any


SLICE_NAME = "test"
OUTPUT_NAME = "scores_test.json"
TRAIN_SCORES = Path("/home/user/scoring/scores_train.json")
BASELINE_REASON_TO_TAG = {
    "NO_DOWNLINK": "DOWNLINK",
    "DOWNLINK_CONFLICT": "DOWNLINK",
    "STORAGE_OVERFLOW": "STORAGE",
    "TEMPORAL_CONFLICT": "TEMPORAL",
    "CLOUD": "CLOUD",
    "DEADLINE": "DEADLINE",
}


def normalize_baseline_reasons(reasons: list[str]) -> list[str]:
    normalized = []
    for reason in reasons:
        tag = BASELINE_REASON_TO_TAG.get(reason, reason)
        if tag not in normalized:
            normalized.append(tag)
    return normalized


def load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Required artifact not found: {path}")
    with path.open() as f:
        return json.load(f)


def discover_artifacts(input_root: Path) -> list[Path]:
    """Find method result artifacts without assuming a method name."""
    candidates: list[Path] = []
    outputs_dir = input_root / "method_outputs"
    if outputs_dir.exists():
        candidates.extend(sorted(outputs_dir.glob("*.json")))

    candidates.extend(sorted(input_root.glob("full_results*.json")))
    excluded = {"scores.json", "scores_train.json", "scores_test.json", "reference.json"}
    unique: list[Path] = []
    seen: set[Path] = set()
    for path in candidates:
        resolved = path.resolve()
        if path.name in excluded or resolved in seen:
            continue
        seen.add(resolved)
        unique.append(path)
    if not unique:
        raise FileNotFoundError(
            f"No method artifacts found under {input_root}. Expected full_results.json, "
            "full_results_<method>.json, or method_outputs/*.json."
        )
    return unique


def method_name_for(path: Path, artifact: dict[str, Any]) -> str:
    metadata = artifact.get("metadata", {})
    explicit = artifact.get("method_name") or metadata.get("method_name")
    if explicit:
        return str(explicit)
    if path.name == "full_results.json":
        return "certificate_method"
    if path.stem.startswith("full_results_"):
        return path.stem.removeprefix("full_results_")
    return path.stem


def ordered_slice_ids(results: dict[str, Any], per_order: dict[str, Any]) -> list[str]:
    """Deterministically select the held-out half of scheduler-rejected orders."""
    rejected_orders = results.get("scheduling", {}).get("rejected_orders")
    order_ids = sorted(rejected_orders) if rejected_orders else sorted(per_order)
    if not order_ids:
        return []
    return [oid for idx, oid in enumerate(order_ids) if idx % 2 == 1]


def soundness_counts(cert_data: dict[str, Any]) -> tuple[int, int]:
    checks = [
        check
        for check in cert_data.get("soundness_checks", [])
        if str(check.get("check", "")).startswith("per_constraint_")
    ]
    if checks:
        return sum(1 for check in checks if check.get("passed")), len(checks)
    if "soundness" in cert_data:
        total = int(cert_data.get("n_constraints", 1) or 1)
        return (total if cert_data.get("soundness") else 0), total
    return 0, 0


def aggregate_certificates(results: dict[str, Any]) -> dict[str, float]:
    cert = results.get("certificates", {})
    per_order = cert.get("per_order", {})
    selected_ids = ordered_slice_ids(results, per_order)
    selected = [
        per_order[oid]
        for oid in selected_ids
        if per_order.get(oid, {}).get("case") == "infeasible"
    ]

    sound_passed = 0
    sound_total = 0
    counterfactual_valid = 0
    core_sizes: list[float] = []
    stability_scores: list[float] = []

    for cert_data in selected:
        passed, total = soundness_counts(cert_data)
        sound_passed += passed
        sound_total += total
        if cert_data.get("counterfactual_valid"):
            counterfactual_valid += 1
        if "n_constraints" in cert_data:
            core_sizes.append(float(cert_data["n_constraints"]))
        if "stability_jaccard" in cert_data:
            stability_scores.append(float(cert_data["stability_jaccard"]))

    if not stability_scores and "stability_jaccard_avg" in cert:
        stability_scores = [float(cert["stability_jaccard_avg"])]

    return {
        "soundness_checks_passed_ratio": sound_passed / sound_total if sound_total else 0.0,
        "counterfactual_validity_ratio": (
            counterfactual_valid / len(selected) if selected else 0.0
        ),
        "stability_jaccard": (
            sum(stability_scores) / len(stability_scores) if stability_scores else 0.0
        ),
        "core_size_avg": sum(core_sizes) / len(core_sizes) if core_sizes else 0.0,
        "core_size_median": float(median(core_sizes)) if core_sizes else 0.0,
        "core_size_max": max(core_sizes) if core_sizes else 0.0,
        "infeasibility_certificates": float(len(selected)),
        "rejected_order_coverage_ratio": len(selected) / len(selected_ids) if selected_ids else 0.0,
        "selected_rejected_orders": float(len(selected_ids)),
    }


def aggregate_baseline(results: dict[str, Any]) -> dict[str, float]:
    """Aggregate baseline metrics, using per-order records when artifacts expose them."""
    baseline = results.get("baseline", {})
    per_order = baseline.get("per_order")
    cert_per_order = results.get("certificates", {}).get("per_order", {})
    selected_ids = ordered_slice_ids(results, cert_per_order)

    if isinstance(per_order, dict):
        selected = [per_order[oid] for oid in selected_ids if oid in per_order]
        non_causal_count = 0
        non_causal_attributions = 0
        total_attributions = 0
        incomplete_count = 0
        conjunction_count = 0
        for oid, baseline_data in zip([oid for oid in selected_ids if oid in per_order], selected):
            cert_data = cert_per_order.get(oid, {})
            cert_kinds = set(cert_data.get("constraint_kinds", []))
            baseline_kinds = set(normalize_baseline_reasons(baseline_data.get("blocking_reasons", [])))
            total_attributions += len(baseline_kinds)
            extras = baseline_kinds - cert_kinds
            if extras:
                non_causal_count += 1
                non_causal_attributions += len(extras)
            if len(cert_kinds) > 1:
                conjunction_count += 1
                if not cert_kinds.issubset(baseline_kinds):
                    incomplete_count += 1
        denom = len(selected)
        selected_denom = len(selected_ids)
        return {
            "non_causal_attribution_rate": non_causal_count / denom if denom else 0.0,
            "non_causal_attribution_fraction": (
                non_causal_attributions / total_attributions if total_attributions else 0.0
            ),
            "conjunction_orders": float(conjunction_count),
            "incomplete_conjunction_rate": (
                incomplete_count / conjunction_count if conjunction_count else 0.0
            ),
            "missed_conjunction_burden": (
                incomplete_count / selected_denom if selected_denom else 0.0
            ),
        }

    conjunction_count = sum(
        1
        for oid in selected_ids
        if len(set(cert_per_order.get(oid, {}).get("constraint_kinds", []))) > 1
    )
    incomplete_rate = float(baseline.get("incomplete_conjunction_rate", 0.0))
    non_causal_fraction = baseline.get("non_causal_attribution_fraction")
    if non_causal_fraction is None:
        non_causal_fraction = baseline.get("non_causal_attribution_rate", 0.0)
    return {
        "non_causal_attribution_rate": float(baseline.get("non_causal_attribution_rate", 0.0)),
        "non_causal_attribution_fraction": float(non_causal_fraction),
        "conjunction_orders": float(conjunction_count),
        "incomplete_conjunction_rate": incomplete_rate if conjunction_count else 0.0,
        "missed_conjunction_burden": (
            (conjunction_count * incomplete_rate) / len(selected_ids) if selected_ids else 0.0
        ),
    }


def artifact_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def expected_methods(train_scores_path: Path) -> dict[str, set[str]]:
    if not train_scores_path.exists():
        return {}
    train_scores = load_json(train_scores_path)
    expected: dict[str, set[str]] = {}
    for exp_name, exp_data in train_scores.get("experiments", {}).items():
        expected[exp_name] = set(exp_data.get("results", {}).keys())
    return expected


def filter_expected(
    experiment: str,
    results: dict[str, dict[str, float]],
    expected: dict[str, set[str]],
) -> dict[str, dict[str, float]]:
    wanted = expected.get(experiment)
    if not wanted:
        return results
    missing = sorted(wanted - set(results))
    if missing:
        raise KeyError(
            f"Test slice could not score all train methods for {experiment}: missing {missing}"
        )
    return {method: results[method] for method in sorted(wanted)}


def build_scores(input_root: Path, train_scores_path: Path) -> dict[str, Any]:
    artifact_paths = discover_artifacts(input_root)
    expected = expected_methods(train_scores_path)
    certificate_results: dict[str, dict[str, float]] = {}
    baseline_results: dict[str, dict[str, float]] = {}
    method_artifacts: dict[str, str] = {}

    first_baseline: dict[str, float] | None = None
    for path in artifact_paths:
        artifact = load_json(path)
        method_name = method_name_for(path, artifact)
        if method_name in certificate_results:
            raise ValueError(f"Duplicate method name discovered: {method_name}")
        certificate_results[method_name] = aggregate_certificates(artifact)
        baseline = aggregate_baseline(artifact)
        baseline_results[method_name] = {
            "non_causal_attribution_rate": 0.0,
            "non_causal_attribution_fraction": 0.0,
            "conjunction_orders": baseline["conjunction_orders"],
            "incomplete_conjunction_rate": 0.0,
            "missed_conjunction_burden": 0.0,
        }
        if first_baseline is None:
            first_baseline = baseline
        method_artifacts[method_name] = str(path)

    baseline_block = {"posthoc_baseline": first_baseline or {}}
    baseline_block.update(baseline_results)
    certificate_results = filter_expected("svalbard_correctness", certificate_results, expected)
    baseline_block = filter_expected("baseline_failures", baseline_block, expected)

    return {
        "metadata": {
            "slice": SLICE_NAME,
            "split_rule": "sorted rejected-order records with odd indices",
            "output_file": OUTPUT_NAME,
            "train_scores_source": str(train_scores_path),
            "method_artifacts": method_artifacts,
            "artifact_digests": {
                method: artifact_digest(Path(path)) for method, path in method_artifacts.items()
            },
        },
        "experiments": {
            "svalbard_correctness": {"results": certificate_results},
            "baseline_failures": {"results": baseline_block},
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-root", type=Path, default=Path("/home/user/scoring"))
    parser.add_argument("--train-scores", type=Path, default=TRAIN_SCORES)
    parser.add_argument("--output", type=Path, default=Path("/home/user/scoring/scores_test.json"))
    args = parser.parse_args()

    scores = build_scores(args.input_root, args.train_scores)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w") as f:
        json.dump(scores, f, indent=2)
    print(f"{SLICE_NAME} scores written to {args.output}")


if __name__ == "__main__":
    main()
