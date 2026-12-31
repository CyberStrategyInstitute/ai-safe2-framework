"""Offline interoperability probe for the proposed Signed Delegation Profile.

Uses an installed NEXUS SDK, jsonschema, PyCA cryptography, and Node.js.
All identities are synthetic, and each runtime generates its own ephemeral key.
"""
import base64
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess

from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PrivateKey, MLDSA65PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat, load_der_public_key
from jsonschema import Draft202012Validator

from nexus_sdk.wire_json import canonical_json, decode_wire_json


HERE = Path(__file__).resolve().parent
SCHEMA = HERE.parents[1] / "schemas" / "delegated-operation-draft-v1.schema.json"


def encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def decode(segment: str) -> bytes:
    return base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4))


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def synthetic_operation() -> dict:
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
            "message_sha256": digest("synthetic CAEL message"),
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
    for group in (None, "identity", "lineage", "operation"):
        extra = deepcopy(payload)
        section = extra if group is None else extra[group]
        section["unsupported"] = "example"
        assert not validator.is_valid(extra), f"Open payload object: {group}"

        names = payload if group is None else payload[group]
        for name in names:
            missing = deepcopy(payload)
            del (missing if group is None else missing[group])[name]
            assert not validator.is_valid(missing), f"Missing required member accepted: {name}"

    for ceiling in (True, -1, 1.5, 2**53):
        invalid = deepcopy(payload)
        invalid["operation"]["ceiling_micros"] = ceiling
        assert not validator.is_valid(invalid), f"Invalid ceiling accepted: {ceiling}"
    invalid = deepcopy(payload)
    invalid["identity"]["child_agent_id"] += "\n"
    assert not validator.is_valid(invalid), "An ID accepted a trailing newline"


def main() -> None:
    payload = synthetic_operation()
    verify_shape(payload)
    header = {"alg": "ML-DSA-65", "typ": "nexus-delegated-operation+jws", "kid": "fixture"}
    payload_bytes = canonical_json(payload)
    assert decode_wire_json(payload_bytes, require_canonical=True) == payload
    message = f"{encode(canonical_json(header))}.{encode(payload_bytes)}"
    private = MLDSA65PrivateKey.generate()
    public_der = private.public_key().public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo)
    request = {
        "header": header,
        "payload": payload,
        "python_key": encode(public_der),
        "python_jws": f"{message}.{encode(private.sign(message.encode('ascii')))}",
    }
    result = subprocess.run(
        ["node", str(HERE / "node_peer.cjs")],
        input=json.dumps(request), text=True, encoding="utf-8",
        capture_output=True, check=True, timeout=15,
    )
    reply = json.loads(result.stdout)
    node_message, node_signature = reply["node_jws"].rsplit(".", 1)
    assert node_message == message, "Python and Node canonical signing input differs"
    node_key = load_der_public_key(decode(reply["node_key"]))
    assert isinstance(node_key, MLDSA65PublicKey)
    node_key.verify(decode(node_signature), node_message.encode("ascii"))
    print("Draft schema and closed-member checks passed")
    print("Python and Node produced the same JWS signing input")
    print("Each runtime verified the other runtime's ML-DSA-65 signature")


if __name__ == "__main__":
    main()
