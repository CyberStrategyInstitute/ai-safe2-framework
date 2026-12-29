"""Packaged JSON Schema discovery and redacted structural validation."""

from __future__ import annotations

import json
from importlib.resources import files

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

SCHEMAS = {
    "deployment-readiness-v1": "deployment-readiness-v1.schema.json",
    "onboarding-plan-v1": "onboarding-plan-v1.schema.json",
    "onboarding-result-v1": "onboarding-result-v1.schema.json",
    "adapter-descriptor-v1": "adapter-descriptor-v1.schema.json",
    "adapter-evidence-v1": "adapter-evidence-v1.schema.json",
    "adapter-conformance-v1": "adapter-conformance-v1.schema.json",
    "project-assessment-v1": "project-assessment-v1.schema.json",
    "project-scan-evidence-v1": "project-scan-evidence-v1.schema.json",
    "aism-remediation-source-v1": "aism-remediation-source-v1.schema.json",
    "aism-remediation-plan-v1": "aism-remediation-plan-v1.schema.json",
    "operational-truth-source-v1": "operational-truth-source-v1.schema.json",
    "operational-truth-manifest-v1": "operational-truth-manifest-v1.schema.json",
    "change-monitor-v1": "change-monitor-v1.schema.json",
    "assessment-scope-source-v1": "assessment-scope-source-v1.schema.json",
    "assessment-scope-manifest-v1": "assessment-scope-manifest-v1.schema.json",
    "change-attribution-source-v1": "change-attribution-source-v1.schema.json",
    "change-attribution-manifest-v1": "change-attribution-manifest-v1.schema.json",
    "release-readiness-source-v1": "release-readiness-source-v1.schema.json",
    "release-readiness-manifest-v1": "release-readiness-manifest-v1.schema.json",
    "failure-source-v1": "failure-source-v1.schema.json",
    "failure-diagnosis-v1": "failure-diagnosis-v1.schema.json",
    "system-identity-source-v1": "system-identity-source-v1.schema.json",
    "system-identity-manifest-v1": "system-identity-manifest-v1.schema.json",
    "harness-source-v1": "harness-source-v1.schema.json",
    "harness-evidence-v1": "harness-evidence-v1.schema.json",
    "pytest-capture-v1": "pytest-capture-v1.schema.json",
    "usage-summary-v1": "usage-summary-v1.schema.json",
    "report-attestation-v1": "report-attestation-v1.schema.json",
    "tool-result-v1": "tool-result-v1.schema.json",
    "test-result-v1": "test-result-v1.schema.json",
    "task-receipt-input-v1": "task-receipt-input-v1.schema.json",
    "task-receipt-v1": "task-receipt-v1.schema.json",
    "claim-audit-source-v1": "claim-audit-source-v1.schema.json",
    "claim-audit-v1": "claim-audit-v1.schema.json",
    "installation-check-v1": "installation-check-v1.schema.json",
    "dependency-audit-v1": "dependency-audit-v1.schema.json",
    "acceptance-report-v1": "acceptance-report-v1.schema.json",
    "challenge-bundle": "challenge-bundle-v1.schema.json",
    "challenge-run": "challenge-run-v1.schema.json",
    "challenge-source": "challenge-source-v1.schema.json",
    "challenge-comparison": "challenge-comparison-v1.schema.json",
    "challenge-execution-plan-v1": "challenge-execution-plan-v1.schema.json",
    "challenge-execution-receipt-v1": "challenge-execution-receipt-v1.schema.json",
    "aism-assessment-v1": "aism-assessment-v1.schema.json",
    "discovery-v1": "discovery-v1.schema.json",
    "discovery-drift-v1": "discovery-drift-v1.schema.json",
    "environment-posture-v1": "environment-posture-v1.schema.json",
    "environment-policy-v1": "environment-policy-v1.schema.json",
    "environment-policy-decision-v1": "environment-policy-decision-v1.schema.json",
    "friction-event-v1": "friction-event-v1.schema.json",
    "friction-summary-v1": "friction-summary-v1.schema.json",
    "run-manifest-v1": "run-manifest-v1.schema.json",
    "nexus-evidence-v1": "nexus-evidence-v1.schema.json",
    "skillspector-evidence-v1": "skillspector-evidence-v1.schema.json",
    "decision-request-v1": "decision-request-v1.schema.json",
    "decision-result-v1": "decision-result-v1.schema.json",
    "decision-routing-policy-v1": "decision-routing-policy-v1.schema.json",
    "development-policy-v1": "development-policy-v1.schema.json",
    "development-plan-source-v1": "development-plan-source-v1.schema.json",
    "development-plan-v1": "development-plan-v1.schema.json",
    "development-receipt-source-v1": "development-receipt-source-v1.schema.json",
    "development-receipt-v1": "development-receipt-v1.schema.json",
    "review-policy-v1": "review-policy-v1.schema.json",
    # Hosted schema contract with a local CLI description update; the test pins and compares
    # that single allowed metadata-field delta.
    "aisafe2-project-manifest-1": "aisafe2-project-manifest-1.schema.json",
    "manifest-collection-notes-v1": "manifest-collection-notes-v1.schema.json",
    "mcp-integrity-lock-v1": "mcp-integrity-lock-v1.schema.json",
    "mcp-profile-v3.5": "mcp-profile-v3.5.schema.json",
    "skill-inventory-v1": "skill-inventory-v1.schema.json",
    "skill-gate-v1": "skill-gate-v1.schema.json",
    "provider-text-scan-v1": "provider-text-scan-v1.schema.json",
    "skill-admission-source-v1": "skill-admission-source-v1.schema.json",
    "skill-admission-receipt-v1": "skill-admission-receipt-v1.schema.json",
    "skill-trust-store-v1": "skill-trust-store-v1.schema.json",
    "skill-revocations-v1": "skill-revocations-v1.schema.json",
    "skill-runtime-request-v1": "skill-runtime-request-v1.schema.json",
    "skill-admission-verification-v1": "skill-admission-verification-v1.schema.json",
    "manifest-collection-status-v1": "manifest-collection-status-v1.schema.json",
    "external-manifest-receipt-v1": "external-manifest-receipt-v1.schema.json",
    "partial-manifest-publication-receipt-v1": "partial-manifest-publication-receipt-v1.schema.json",
}


def schema_text(name: str) -> str:
    resource = files("safe2.data").joinpath(SCHEMAS[name])
    return resource.read_text(encoding="utf-8")


def _schemas() -> dict[str, dict[str, object]]:
    return {name: json.loads(schema_text(name)) for name in SCHEMAS}


def _registry(schemas: dict[str, dict[str, object]]) -> Registry:
    registry = Registry()
    for document in schemas.values():
        schema_id = str(document["$id"])
        registry = registry.with_resource(schema_id, Resource.from_contents(document))
    return registry


def _safe_instance_path(parts: list[object]) -> str:
    rendered = "$"
    for part in parts:
        if isinstance(part, int):
            rendered += f"[{part}]"
        else:
            rendered += "." + str(part)[:80]
    return rendered


def validate_artifact(name: str, artifact: object) -> list[dict[str, str]]:
    """Return redacted structural violations for one packaged contract."""
    schemas = _schemas()
    validator = Draft202012Validator(
        schemas[name],
        registry=_registry(schemas),
        format_checker=Draft202012Validator.FORMAT_CHECKER,
    )
    violations = sorted(
        validator.iter_errors(artifact),
        key=lambda item: tuple(str(part) for part in item.absolute_path),
    )
    return [
        {
            "instance_path": _safe_instance_path(list(error.absolute_path)),
            "validator": str(error.validator),
            "schema_path": "/".join(str(part) for part in error.absolute_schema_path),
        }
        for error in violations
    ]
