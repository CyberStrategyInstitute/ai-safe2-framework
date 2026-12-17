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
    assert "collect_evidence" not in request
    assert request["profile"] == PQ_PROFILE
    assert request["endpoint"] == "https://remote.example:8443/message:send"
    assert request["peer_uri"] == "spiffe://remote.example/agent/remote"
    assert request["body"]["message"] == {
        "role": "ROLE_USER",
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


@pytest.mark.parametrize("mode", ["valid", "missing", "wrong_direction", "unsupported_cipher", "extra"])
def test_protected_observation_is_validated_and_exported(channel, envelope, monkeypatch, mode):
    protected, dispatched = channel
    observation = {
        "direction": "outbound",
        "protocol": "TLS 1.3",
        "key_exchange_group": "X25519MLKEM768",
        "cipher_suite": "TLS_AES_256_GCM_SHA384",
        "alpn": "http/1.1",
        "handshake": "full",
        "peer_leaf_public_key": "ML-DSA-65",
    }
    if mode == "wrong_direction":
        observation["direction"] = "inbound"
    elif mode == "unsupported_cipher":
        observation["cipher_suite"] = []
    elif mode == "extra":
        observation["private_key"] = "must never be collected"

    async def exchange(request):
        dispatched.append(request)
        body = {"message": {"messageId": "reply"}, "transport_evidence": observation}
        result = {"status": "ok", "profile": PQ_PROFILE, "body": body}
        if mode != "missing":
            result["transport_evidence"] = observation
        return result

    monkeypatch.setattr(protected, "_exchange", exchange)
    task = protected.send_task_with_evidence(envelope, "remote")
    if mode != "valid":
        with pytest.raises(ProtectedChannelError) as error:
            asyncio.run(task)
        assert error.value.code == "transport_protocol_error"
        assert len(dispatched) == 1
        return

    exchange_result = asyncio.run(task)
    (request,) = dispatched
    assert request["collect_evidence"] is True
    assert "transport_evidence" not in request["body"]
    assert exchange_result.response["message"]["messageId"] == "reply"
    document = exchange_result.transport_evidence.to_cyclonedx()
    assert document["bomFormat"] == "CycloneDX" and document["specVersion"] == "1.6"
    protocol = document["components"][-1]["cryptoProperties"]["protocolProperties"]
    expected_refs = {"crypto:X25519MLKEM768", "crypto:ML-DSA-65"}
    assert set(protocol["cryptoRefArray"]) == expected_refs
    (cipher,) = protocol["cipherSuites"]
    assert cipher["name"] == observation["cipher_suite"]
    assert set(cipher["algorithms"]) | expected_refs == {
        component["bom-ref"] for component in document["components"][:-1]
    }
    for detail in ("remote.example", "did:nexus", "msg-1", "Inspect the sample.", "reply"):
        assert detail not in str(document)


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


def test_protected_batch_isolates_failures_and_correlates_out_of_order_replies(
    channel, envelope, monkeypatch
):
    protected, dispatched = channel
    local = envelope["sender"]["agent_did"]
    peers = {
        name: EnrolledAgentPeer(
            agent_did=f"did:nexus:{name}",
            workload_uri=f"spiffe://{name}.example/agent/worker",
            endpoint=f"https://{name}.example/message:send",
            trust_bundle=protected._peers["remote"].trust_bundle,
        )
        for name in ("slow", "fast", "timeout")
    }
    protected._peers.update(peers)

    def task(name, message_id):
        return {
            **envelope,
            "sender": {"agent_did": local},
            "recipient": {"agent_did": f"did:nexus:{name}"},
            "message_id": message_id,
            "content": {"goal": f"Private payload for {name}"},
        }

    completed = []

    async def exchange(request):
        payload = request["body"]["message"]
        name = payload["metadata"]["nexusRecipientDID"].split(":")[-1]
        dispatched.append((name, payload))
        if name == "timeout":
            raise ProtectedChannelError("transport_timeout")
        if name == "slow":
            await fast_replied.wait()
        else:
            fast_replied.set()
        completed.append(name)
        # A peer can choose its own reply ID, so both use the same one here.
        return {
            "status": "ok",
            "profile": PQ_PROFILE,
            "body": {"message": {"messageId": "local-reply", "parts": [{"text": name}]}},
        }

    async def send():
        nonlocal fast_replied
        fast_replied = asyncio.Event()
        return await NEXUSAIBridge().send_protected_tasks(
            {
                "slow": task("slow", "request-a"),
                "fast": task("fast", "request-b"),
                "timeout": task("timeout", "request-c"),
                "unknown": task("unknown", "request-d"),
                "remote": task("fast", "wrong-recipient"),
            },
            protected,
        )

    fast_replied = None
    monkeypatch.setattr(protected, "_exchange", exchange)
    result = asyncio.run(send())
    assert list(result) == ["slow", "fast", "timeout", "unknown", "remote"]
    assert completed == ["fast", "slow"]
    for name, message_id in (("slow", "request-a"), ("fast", "request-b")):
        assert result[name].status == "reply_received"
        assert result[name].recipient_did == f"did:nexus:{name}"
        assert result[name].message_id == message_id
        assert result[name].response["message"]["parts"] == [{"text": name}]
    assert (result["timeout"].status, result["timeout"].code) == (
        "outcome_unknown",
        "transport_timeout",
    )
    assert (result["unknown"].status, result["unknown"].code) == ("not_sent", "peer_not_enrolled")
    assert (result["remote"].status, result["remote"].code) == ("not_sent", "recipient_mismatch")
    assert [name for name, _ in dispatched] == ["slow", "fast", "timeout"]
    for name, payload in dispatched:
        assert payload["parts"] == [{"text": f"Private payload for {name}"}]


def test_protected_batch_expires_queued_work_without_dispatch(channel, envelope, monkeypatch):
    protected, dispatched = channel
    same_config = protected._peers["remote"]
    protected._peers["other"] = EnrolledAgentPeer(
        "did:nexus:other",
        "spiffe://remote.example/agent/other",
        same_config.endpoint,
        same_config.trust_bundle,
    )
    other = {**envelope, "message_id": "msg-2", "recipient": {"agent_did": "did:nexus:other"}}

    async def slow_response(request):
        dispatched.append(request)
        await asyncio.sleep(0.1)
        return {"status": "ok", "profile": PQ_PROFILE, "body": {"task": {"id": "t1"}}}

    monkeypatch.setattr(protected, "_exchange", slow_response)
    results = asyncio.run(
        protected.send_tasks(
            {"remote": envelope, "other": other}, concurrency=1, queue_timeout=0.05
        )
    )
    assert results["remote"].status == "reply_received"
    assert (results["other"].status, results["other"].code) == (
        "not_sent",
        "delivery_queue_expired",
    )
    assert len(dispatched) == 1


def test_protected_batch_rejects_duplicate_message_ids_before_dispatch(channel, envelope):
    protected, dispatched = channel
    remote = protected._peers["remote"]
    protected._peers["other"] = EnrolledAgentPeer(
        "did:nexus:other",
        "spiffe://remote.example/agent/other",
        remote.endpoint,
        remote.trust_bundle,
    )
    other = {**envelope, "recipient": {"agent_did": "did:nexus:other"}}

    with pytest.raises(ValueError, match="unique message IDs"):
        asyncio.run(protected.send_tasks({"remote": envelope, "other": other}))
    assert not dispatched


@pytest.mark.parametrize(
    "body",
    [{}, {"task": {}}, {"message": {"messageId": "reply"}, "task": {"id": "task"}}],
)
def test_protected_batch_treats_unsupported_reply_as_unknown(channel, envelope, monkeypatch, body):
    protected, _ = channel

    async def exchange(request):
        return {"status": "ok", "profile": PQ_PROFILE, "body": body}

    monkeypatch.setattr(protected, "_exchange", exchange)
    result = asyncio.run(protected.send_tasks({"remote": envelope}))["remote"]
    assert (result.status, result.code, result.response) == (
        "outcome_unknown",
        "response_rejected",
        None,
    )


@pytest.mark.parametrize(
    "recovery_response",
    [
        {"messageId": "another-id"},
        {"nexusRecipientDID": "did:nexus:other"},
        {"admission": "not_recorded"},
    ],
)
def test_admission_fence_needs_a_matching_committed_decision(
    channel, envelope, monkeypatch, recovery_response
):
    protected, dispatched = channel

    async def exchange(request):
        dispatched.append(request)
        return {
            "status": "ok",
            "profile": PQ_PROFILE,
            "body": {
                **request["body"],
                "admission": "fenced",
                "enrollmentRevision": 1,
                **recovery_response,
            },
        }

    monkeypatch.setattr(protected, "_exchange", exchange)
    with pytest.raises(ProtectedChannelError) as error:
        asyncio.run(protected.fence_admission(envelope, "remote"))
    assert error.value.code == "response_rejected"
    (request,) = dispatched
    assert request["operation"] == "fence_admission"
    assert request["body"] == {
        "profile": PQ_PROFILE,
        "messageId": "msg-1",
        "nexusSenderDID": "did:nexus:local",
        "nexusRecipientDID": "did:nexus:remote",
    }


@pytest.mark.parametrize(
    "result_kind,expected_error",
    [
        ("valid", None),
        ("wrong_id", "response_rejected"),
        ("recorded", "response_rejected"),
        ("no_observation", "transport_protocol_error"),
        ("unsupported", "admission_recovery_unsupported"),
    ],
)
def test_route_check_requires_a_correlated_no_admission_reply(
    channel, monkeypatch, result_kind, expected_error
):
    protected, dispatched = channel

    async def exchange(request):
        dispatched.append(request)
        if result_kind == "unsupported":
            return {"status": "rejected", "code": "admission_recovery_unsupported"}
        body = {**request["body"], "admission": "not_recorded", "enrollmentRevision": 3}
        if result_kind == "wrong_id":
            body["messageId"] = "wrong"
        if result_kind == "recorded":
            body["admission"] = "admitted"
        result = {"status": "ok", "profile": PQ_PROFILE, "body": body}
        if result_kind != "no_observation":
            result["transport_evidence"] = {
                "direction": "outbound",
                "protocol": "TLS 1.3",
                "key_exchange_group": "X25519MLKEM768",
                "cipher_suite": "TLS_AES_256_GCM_SHA384",
                "alpn": "http/1.1",
                "handshake": "full",
                "peer_leaf_public_key": "ML-DSA-65",
            }
        return result

    monkeypatch.setattr(protected, "_exchange", exchange)
    call = protected.check_route(
        "remote", sender_did="did:nexus:local", recipient_did="did:nexus:remote"
    )
    if expected_error:
        with pytest.raises(ProtectedChannelError) as error:
            asyncio.run(call)
        assert error.value.code == expected_error
    else:
        observed = asyncio.run(call)
        assert observed.enrollment_revision == 3
        assert observed.probe_id == dispatched[0]["body"]["messageId"]
        assert observed.recipient_did == "did:nexus:remote"
        assert observed.transport_evidence.direction == "outbound"
    (request,) = dispatched
    assert request["operation"] == "check_admission"
    assert request["collect_evidence"] is True
    assert set(request["body"]) == {
        "profile", "messageId", "nexusSenderDID", "nexusRecipientDID"
    }
