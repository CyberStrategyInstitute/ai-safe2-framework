"""Offline interoperability probe for the Signed Delegation Profile.

Uses an installed NEXUS SDK, jsonschema, PyCA cryptography, and Node.js.
All identities are synthetic, and each runtime generates its own ephemeral key.
"""
import base64
import hashlib
import json
import subprocess
from copy import deepcopy
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PrivateKey, MLDSA65PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat, load_der_public_key
from jsonschema import Draft202012Validator
from nexus_sdk.cael import CAELEnvelope, CAELSender, Performative
from nexus_sdk.delegated_operation import (
    AuthenticatedDelegationContext,
    DelegatedOperation,
    DelegatedOperationVerifier,
    DelegationError,
    DelegationStatus,
    EnrolledDelegationKey,
    EnrollmentBinding,
    sign_delegated_operation,
)
from nexus_sdk.wire_json import canonical_json, decode_wire_json

HERE = Path(__file__).resolve().parent
SCHEMA = HERE.parents[1] / "schemas" / "delegated-operation-v1.schema.json"
NOW = 1800000020
WORKLOAD = "spiffe://example.test/workload"


def encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def decode(segment: str) -> bytes:
    return base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4))


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def synthetic_operation(cael_message: bytes) -> dict:
    return {
        "profile": "nexus-delegated-operation/1",
        "purpose": "delegated-read",
        "identity": {
            "tenant_id": "tenant-example", "workspace_id": "workspace-example",
            "principal_id": "principal-example", "operator_id": "operator-example",
            "issuer_id": "issuer-example", "parent_agent_id": "agent-parent",
            "child_agent_id": "agent-child", "recipient_id": "gateway-example",
            "audience": "urn:nexus:gateway:sandbox",
        },
        "lineage": {
            "message_id": "message-child", "parent_message_id": "message-parent",
            "task_id": "task-example", "parent_grant_id": "grant-parent",
            "child_grant_id": "grant-child",
            "message_sha256": hashlib.sha256(cael_message).hexdigest(),
        },
        "operation": {
            "operation_id": "operation-example", "tool_id": "search-read",
            "destination_id": "public-search", "account_id": "account-example",
            "credential_version": "credential-example-v1", "review_id": "review-example",
            "destination_sha256": digest("synthetic destination"),
            "catalog_sha256": digest("synthetic catalog"),
            "recipe_sha256": digest("synthetic recipe"),
            "input_sha256": digest("synthetic input"),
            "goal_sha256": digest("synthetic goal"),
            "quote_sha256": digest("synthetic quote"),
            "currency": "USD", "ceiling_micros": 3000,
        },
        "issued_at": 1800000000, "expires_at": 1800000180,
        "challenge": digest("synthetic challenge"),
    }


def verify_shape(payload: dict) -> None:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    validator.validate(payload)
    assert DelegatedOperation.from_dict(payload).to_dict() == payload

    def reject(invalid: dict) -> None:
        assert not validator.is_valid(invalid)
        try:
            DelegatedOperation.from_dict(invalid)
        except DelegationError:
            return
        raise AssertionError("SDK accepted a structurally invalid profile payload")

    for group in (None, "identity", "lineage", "operation"):
        extra = deepcopy(payload)
        section = extra if group is None else extra[group]
        section["unsupported"] = "example"
        reject(extra)

        names = payload if group is None else payload[group]
        for name in names:
            missing = deepcopy(payload)
            del (missing if group is None else missing[group])[name]
            reject(missing)

    for ceiling in (True, -1, 1.5, 2**53):
        invalid = deepcopy(payload)
        invalid["operation"]["ceiling_micros"] = ceiling
        reject(invalid)
    invalid = deepcopy(payload)
    invalid["identity"]["child_agent_id"] += "\n"
    reject(invalid)


def main() -> None:
    envelope = CAELEnvelope(
        sender=CAELSender("agent-child", WORKLOAD),
        recipient_did="gateway-example",
        performative=Performative.TOOL_CALL,
        goal="Synthetic public read",
        message_id="message-child",
        parent_message_id="message-parent",
        task_id="task-example",
    )
    cael_message = envelope.to_json().encode("utf-8")
    payload = synthetic_operation(cael_message)
    verify_shape(payload)
    header = {"alg": "ML-DSA-65", "typ": "nexus-delegated-operation+jws", "kid": "python-fixture"}
    payload_bytes = canonical_json(payload)
    assert decode_wire_json(payload_bytes, require_canonical=True) == payload
    private = MLDSA65PrivateKey.generate()
    public_der = private.public_key().public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo)
    jws = sign_delegated_operation(
        payload, cael_message=cael_message, key_id=header["kid"], signer=private,
        expected_public_key=private.public_key().public_bytes_raw(),
    )
    request = {
        "header": header,
        "payload": payload,
        "python_key": encode(public_der),
        "python_jws": jws.decode("ascii"),
    }
    result = subprocess.run(
        ["node", str(HERE / "node_peer.cjs")],
        input=json.dumps(request), text=True, encoding="utf-8",
        capture_output=True, check=True, timeout=15,
    )
    reply = json.loads(result.stdout)
    node_message, _ = reply["node_jws"].rsplit(".", 1)
    node_header = canonical_json({**header, "kid": "node-fixture"})
    assert node_message == f"{encode(node_header)}.{encode(payload_bytes)}"
    node_key = load_der_public_key(decode(reply["node_key"]))
    assert isinstance(node_key, MLDSA65PublicKey)
    binding = EnrollmentBinding(
        "tenant-example", "workspace-example", WORKLOAD, "agent-child",
        "issuer-example", "node-fixture",
    )
    enrollment = EnrolledDelegationKey(
        binding, node_key.public_bytes_raw(), 1800000000, 1800000180, NOW, "fixture-revision", False,
    )
    context = AuthenticatedDelegationContext(
        "tenant-example", "workspace-example", WORKLOAD, "agent-child",
        "gateway-example", "urn:nexus:gateway:sandbox",
    )
    verifier = DelegatedOperationVerifier({binding: enrollment}.get, clock=lambda: NOW)
    verified = verifier.verify(
        reply["node_jws"].encode("ascii"), context=context, cael_message=cael_message,
    )
    assert verified.status is DelegationStatus.VERIFIED, verified
    assert verified.verified is not None and verified.verified.terms.to_dict() == payload
    print("SDK and JSON Schema agree on closed payload shape")
    print("Python and Node produced the same JWS signing input")
    print("Each runtime verified the other runtime's ML-DSA-65 signature")


if __name__ == "__main__":
    main()
