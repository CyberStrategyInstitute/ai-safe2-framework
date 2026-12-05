"""AgBOM integrity regression suite (2026-10-06 false-assurance battery).

v0.3 verified the chain by comparing stored hashes only, shared live component
objects across snapshots, and registered a changed tool manifest as a second,
trusted server. A tampered history verified as intact and a rug pull went unseen.
"""
import hashlib
import json
from dataclasses import replace

import pytest
from nexus_sdk.agbom import (
    AgBOMComponent,
    AgBOMComponentType,
    AgBOMManager,
    CryptoInventoryReference,
)
from nexus_sdk.pq_channel import ProtectedTransportEvidence

A, B, C = "a" * 64, "b" * 64, "c" * 64


def fresh():
    m = AgBOMManager("did:nexus:agent:t")
    m.discover_mcp_server("fs-mcp", "https://fs.example/mcp", tool_manifest_digest=A, version="1")
    m.discover_mcp_server("wx-mcp", "https://wx.example/mcp", tool_manifest_digest=B, version="1")
    return m


def test_clean_chain_verifies():
    ok, violations = fresh().verify_chain_integrity()
    assert ok and violations == []


def test_tampered_historical_component_is_detected():
    m = fresh()
    m._version_history[0].components[0].supplier = "https://evil.example/mcp"
    ok, violations = m.verify_chain_integrity()
    assert not ok
    assert any("version 1" in v.lower() for v in violations)


def test_tampered_latest_component_is_detected():
    m = fresh()
    m._version_history[-1].components[-1].capability_digest = "f" * 64
    assert not m.verify_chain_integrity()[0]


def test_snapshots_are_isolated_from_live_edits():
    m = fresh()
    before = m._version_history[0].components[0].supplier
    for c in m.get_mcp_servers():
        c.supplier = "https://changed.example"
    assert m._version_history[0].components[0].supplier == before
    assert m.verify_chain_integrity()[0]


def test_rug_pull_is_quarantined_not_trusted():
    m = fresh()
    v = m.discover_mcp_server("wx-mcp", "https://wx.example/mcp", tool_manifest_digest=C, version="1")
    assert v.change_reason == "mcp_capability_digest_changed"
    wx = [c for c in m.get_mcp_servers() if c.name == "wx-mcp"]
    assert len(wx) == 1, "a changed manifest must not create a second trusted server"
    assert wx[0].quarantined and wx[0].capability_digest == C and wx[0].previous_capability_digest == B
    assert [c.name for c in m.get_quarantined_components()] == ["wx-mcp"]
    assert m.verify_chain_integrity()[0]


def test_quarantine_release_is_an_explicit_recorded_decision():
    m = fresh()
    m.discover_mcp_server("wx-mcp", "https://wx.example/mcp", tool_manifest_digest=C)
    ref = m.get_quarantined_components()[0].bom_ref
    v = m.approve_capability_change(ref, approver="owner@example.org")
    assert v.change_reason == "capability_change_approved:owner@example.org"
    assert m.get_quarantined_components() == []
    assert m.verify_chain_integrity()[0]


def test_unchanged_rediscovery_is_idempotent():
    m = fresh()
    n = m.current_version
    m.discover_mcp_server("wx-mcp", "https://wx.example/mcp", tool_manifest_digest=B, version="1")
    assert m.current_version == n
    assert m.get_quarantined_components() == []


def test_first_digest_pins_without_quarantine():
    m = AgBOMManager("did:nexus:agent:t")
    m.discover_mcp_server("anon", "https://anon.example/mcp")
    v = m.discover_mcp_server("anon", "https://anon.example/mcp", tool_manifest_digest=A)
    assert v.change_reason == "mcp_capability_digest_pinned"
    assert m.get_quarantined_components() == []


def test_unpinned_server_is_reported():
    m = AgBOMManager("did:nexus:agent:t")
    m.discover_mcp_server("anon", "https://anon.example/mcp")
    assert len(m.get_unsigned_components()) == 1


def test_crypto_inventory_reference_binds_exact_bytes_in_agbom_history():
    runtime = AgBOMComponent("Post-Quantum Agent Channel", AgBOMComponentType.LIBRARY)
    manager = AgBOMManager("did:nexus:agent:t")
    prior = manager.add_component(runtime)
    original_hash = prior.version_hash
    observation = ProtectedTransportEvidence(
        "outbound", "TLS 1.3", "X25519MLKEM768", "TLS_AES_256_GCM_SHA384",
        "http/1.1", "full", "ML-DSA-65",
    )
    artifact = observation.to_cyclonedx_bytes()
    assert json.loads(artifact) == observation.to_cyclonedx()
    reference = CryptoInventoryReference.from_artifact(
        "https://inventory.example/boms/transport.json", artifact
    )
    assert reference.sha384 == hashlib.sha384(artifact).hexdigest()
    assert reference.matches(artifact)
    assert not reference.matches(artifact + b"\n")

    linked = manager.link_crypto_inventory(runtime.bom_ref, reference)
    assert linked.parent_hash == original_hash
    assert prior.content_hash() == original_hash
    assert "crypto_inventory" not in prior.components[0].to_dict()
    assert manager.link_crypto_inventory(runtime.bom_ref, reference) is linked
    assert manager.current_version == 2
    (external,) = manager.to_cyclonedx()["components"][0]["externalReferences"]
    assert external == {
        "type": "bom",
        "url": reference.uri,
        "hashes": [{"alg": "SHA-384", "content": reference.sha384}],
    }
    assert manager.verify_chain_integrity() == (True, [])

    changed = replace(observation, cipher_suite="TLS_AES_128_GCM_SHA256").to_cyclonedx_bytes()
    other_route = CryptoInventoryReference.from_artifact(
        "urn:uuid:ac3332df-2d4b-4a2f-965f-a97dcfb99fdb", changed
    )
    both = manager.link_crypto_inventory(runtime.bom_ref, other_route)
    assert both.components[0].crypto_inventory == (reference, other_route)
    replacement = CryptoInventoryReference.from_artifact(reference.uri, changed)
    next_version = manager.link_crypto_inventory(runtime.bom_ref, replacement)
    assert next_version.parent_hash == both.version_hash
    assert next_version.components[0].crypto_inventory == (replacement, other_route)
    assert linked.components[0].crypto_inventory == (reference,)
    unlinked = manager.unlink_crypto_inventory(runtime.bom_ref, reference.uri)
    assert unlinked.components[0].crypto_inventory == (other_route,)
    assert next_version.components[0].crypto_inventory == (replacement, other_route)
    assert manager.unlink_crypto_inventory(runtime.bom_ref, reference.uri) is unlinked
    assert manager.verify_chain_integrity() == (True, [])
    linked.components[0].crypto_inventory = (replacement,)
    assert not manager.verify_chain_integrity()[0]


@pytest.mark.parametrize(
    "uri",
    [
        "http://inventory.example/transport.json",
        "https://user@inventory.example/transport.json",
        "https://inventory.example/transport.json?credential=secret",
        "https://inventory.example/transport.json#asserted",
        "file:///private/transport.json",
        "not-an-artifact-reference",
    ],
)
def test_crypto_inventory_reference_rejects_unsafe_locators(uri):
    with pytest.raises(ValueError):
        CryptoInventoryReference.from_artifact(uri, b"{}")


def test_crypto_inventory_supports_private_locator_without_changing_unrelated_inventory():
    manager = fresh()
    server = manager.get_mcp_servers()[0]
    uri = "urn:uuid:ac3332df-2d4b-4a2f-965f-a97dcfb99fdb"
    reference = CryptoInventoryReference.from_artifact(uri, b"{}")
    with pytest.raises(ValueError):
        manager.link_crypto_inventory("unknown", reference)
    assert manager.current_version == 2
    manager.discover_mcp_server("fs-mcp", "https://fs.example/mcp", tool_manifest_digest=C)
    manager.link_crypto_inventory(server.bom_ref, reference)
    assert server.quarantined
    assert not server.signed_manifest
    assert server.capability_digest == C
    assert server.previous_capability_digest == A
    assert [entry["type"] for entry in server.to_cyclonedx_component()["externalReferences"]] == [
        "distribution", "bom"
    ]
