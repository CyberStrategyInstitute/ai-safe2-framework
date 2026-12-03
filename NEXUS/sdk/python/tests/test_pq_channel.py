import asyncio

import pytest
from nexus_sdk.bridges import NEXUSAIBridge
from nexus_sdk.pq_channel import (
    PQ_PROFILE,
    EnrolledAgentPeer,
    PostQuantumAgentChannel,
    ProtectedChannelError,
    WorkloadCredentials,
)


@pytest.fixture
def channel(tmp_path, monkeypatch):
    local = WorkloadCredentials(
        agent_did="did:nexus:local",
        workload_uri="spiffe://local.example/agent/local",
        certificate_chain=tmp_path / "local-chain.pem",
        private_key=tmp_path / "local-key.pem",
    )
    peer = EnrolledAgentPeer(
        agent_did="did:nexus:remote",
        workload_uri="spiffe://remote.example/agent/remote",
        endpoint="https://remote.example:8443/message:send",
        trust_bundle=tmp_path / "remote-roots.pem",
    )
    protected = PostQuantumAgentChannel(tmp_path / "nexus-pq-transport", local, {"remote": peer})
    dispatched = []

    async def exchange(request):
        dispatched.append(request)
        return {"status": "ok", "profile": PQ_PROFILE, "body": {"message": {"messageId": "reply"}}}

    monkeypatch.setattr(protected, "_exchange", exchange)
    return protected, dispatched


@pytest.fixture
def envelope():
    return {
        "sender": {"agent_did": "did:nexus:local"},
        "recipient": {"agent_did": "did:nexus:remote"},
        "message_id": "msg-1",
        "thread_id": "thread-1",
        "task_id": "task-1",
        "parent_message_id": "msg-parent",
        "content": {"goal": "Inspect the sample."},
        "protocol_bridges": {"a2a_peer": "https://untrusted.example/"},
    }


def test_protected_bridge_uses_enrollment_and_standard_a2a_message(channel, envelope):
    protected, dispatched = channel
    response = asyncio.run(NEXUSAIBridge().send_protected_task(envelope, "remote", protected))

    assert response["message"]["messageId"] == "reply"
    (request,) = dispatched
    assert request["profile"] == PQ_PROFILE
    assert request["endpoint"] == "https://remote.example:8443/message:send"
    assert request["peer_uri"] == "spiffe://remote.example/agent/remote"
    assert request["body"]["message"] == {
        "role": "ROLE_AGENT",
        "messageId": "msg-1",
        "parts": [{"text": "Inspect the sample."}],
        "metadata": {
            "nexusSenderDID": "did:nexus:local",
            "nexusRecipientDID": "did:nexus:remote",
            "nexusThreadId": "thread-1",
            "nexusTaskId": "task-1",
            "nexusParentMessageId": "msg-parent",
        },
    }


@pytest.mark.parametrize(
    "peer_name,field,expected",
    [
        ("unregistered", None, "peer_not_enrolled"),
        ("remote", "sender", "sender_mismatch"),
        ("remote", "recipient", "recipient_mismatch"),
    ],
)
def test_protected_bridge_refuses_before_dispatch(channel, envelope, peer_name, field, expected):
    protected, dispatched = channel
    if field:
        envelope[field]["agent_did"] = "did:nexus:other"
    with pytest.raises(ProtectedChannelError) as error:
        asyncio.run(NEXUSAIBridge().send_protected_task(envelope, peer_name, protected))
    assert error.value.code == expected
    assert not dispatched


def test_no_fallback_on_transport_rejection(channel, envelope, monkeypatch):
    protected, _ = channel

    async def refused(request):
        return {"status": "rejected", "code": "handshake_rejected"}

    async def legacy(*args):
        pytest.fail("the protected route called the legacy bridge")

    monkeypatch.setattr(protected, "_exchange", refused)
    monkeypatch.setattr(NEXUSAIBridge, "send_task", legacy)
    with pytest.raises(ProtectedChannelError) as error:
        asyncio.run(NEXUSAIBridge().send_protected_task(envelope, "remote", protected))
    assert error.value.code == "handshake_rejected"
