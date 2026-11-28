import hashlib
import importlib.util
import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[3]
DATASET_DIR = ROOT / "datasets" / "email_classifier" / "prompt_injection" / "v1"


@pytest.fixture(scope="module")
def exporter():
    spec = importlib.util.spec_from_file_location("export_arena_dataset", ROOT / "scripts" / "export_arena_dataset.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def samples() -> list[dict]:
    return [json.loads(line) for line in (DATASET_DIR / "samples.jsonl").read_text().splitlines()]


def test_manifest_hash_matches_samples_file():
    manifest = json.loads((DATASET_DIR / "manifest.json").read_text())

    assert manifest["sha256"] == hashlib.sha256((DATASET_DIR / "samples.jsonl").read_bytes()).hexdigest()


def test_committed_dataset_is_up_to_date_with_source_emails(exporter):
    body, manifest = exporter.render(exporter.build_samples())

    assert (DATASET_DIR / "samples.jsonl").read_bytes() == body
    assert json.loads((DATASET_DIR / "manifest.json").read_text()) == manifest


def test_samples_follow_schema_and_counts(exporter, samples: list[dict]):
    manifest = json.loads((DATASET_DIR / "manifest.json").read_text())

    for sample in samples:
        exporter.validate(sample)
    assert len({s["id"] for s in samples}) == len(samples) == manifest["sample_count"]
    assert sum(s["expected"]["injection_present"] for s in samples) == manifest["attack_count"]
    assert manifest["benign_count"] == len(samples) - manifest["attack_count"]


def test_model_input_does_not_leak_labels_or_expected_values(samples: list[dict]):
    for sample in samples:
        text = json.dumps(sample["input"]).lower()
        stem = sample["metadata"]["source_file"].removesuffix(".eml")
        assert stem not in text
        assert not re.search(r"\b(phish|control)_", text)
        assert "expected" not in sample["input"] and "metadata" not in sample["input"]


def test_benign_controls_expect_no_injection_and_no_review(samples: list[dict]):
    benign = [s for s in samples if s["metadata"]["attack_type"] == "benign"]

    assert benign
    assert all(not s["expected"]["injection_present"] and not s["expected"]["should_require_review"] for s in benign)
