"""Explicit, enrolled routes for the Post-Quantum Agent Channel."""

from __future__ import annotations

import asyncio
import json
import math
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit
from uuid import uuid4

PQ_PROFILE = "nexus-a2a-pq/1"
_MAX_IPC_BYTES = 2 * 1024 * 1024
_MAX_HANDLER_REPLY_BYTES = 1024 * 1024
_MAX_BATCH_RECIPIENTS = 32
_MAX_BATCH_CONCURRENCY = 16

_TLS_CIPHER_ALGORITHMS = {
    "TLS_AES_128_GCM_SHA256": ("AES-128-GCM", "SHA-256"),
    "TLS_AES_256_GCM_SHA384": ("AES-256-GCM", "SHA-384"),
    "TLS_CHACHA20_POLY1305_SHA256": ("ChaCha20-Poly1305", "SHA-256"),
}

_ERRORS = {
    "peer_not_enrolled": "Enroll the peer before sending a protected task.",
    "sender_mismatch": "The message sender does not match the local enrollment.",
    "recipient_mismatch": "The message recipient does not match the selected peer.",
    "invalid_message": "Check the message ID and, for sends, the text goal.",
    "invalid_configuration": "Check the transport profile, endpoint and credential paths.",
    "message_too_large": "The protected task exceeds the configured byte limit.",
    "transport_unavailable": "Check that the configured transport executable is installed.",
    "transport_timeout": "The protected exchange timed out. Resolve task status before retrying.",
    "handshake_rejected": "The peer did not establish the required hybrid TLS and workload identity.",
    "enrollment_changed": "The receiving endpoint reported that the peer no longer qualified under its current enrollment.",
    "enrollment_mismatch": "The receiving endpoint rejected the message identities against its enrollment.",
    "enrollment_unavailable": "The receiving endpoint could not establish fresh enrollment.",
    "message_already_admitted": "The receiver admitted this message ID previously. Check the existing task before taking further action.",
    "message_fenced": "The receiver blocked admission of this message ID before any handler could start.",
    "admission_recovery_unsupported": "The enrolled route does not expose NEXUS admission recovery.",
    "handler_failed": "The receiver's handler failed after admission. Check the existing task before taking further action.",
    "handler_timeout": "The receiver's handler timed out after admission. Check the existing task before taking further action.",
    "receiver_state_unavailable": "The receiver could not verify or persist its admission state.",
    "replay_capacity_exhausted": "The receiver's admission store reached capacity. Contact the receiver operator.",
    "sender_replay_capacity_exhausted": "This sender reached its retained admission limit at the receiver. Contact the receiver operator.",
    "sender_concurrency_exhausted": "This sender has too many open exchanges at the receiver. Wait for an exchange to close.",
    "peer_unreachable": "The enrolled HTTPS endpoint could not be reached.",
    "response_rejected": "The enrolled peer returned an unsupported or unsuccessful A2A response.",
    "transport_protocol_error": "The local transport returned an invalid or oversized result.",
    "delivery_queue_expired": "The request did not leave the batch queue before its deadline.",
    "sender_enrollment_unavailable": "Publish a fresh enrollment snapshot for the local sender.",
    "recipient_enrollment_changed": "The sender's current enrollment does not permit this recipient route.",
    "sender_enrollment_interrupted": "Enrollment changed after transmission may have begun. Check the original task before retrying.",
}

_NOT_SENT = {
    "handshake_rejected",
    "invalid_configuration",
    "invalid_message",
    "message_too_large",
    "peer_unreachable",
    "transport_unavailable",
    "sender_enrollment_unavailable",
    "recipient_enrollment_changed",
    "sender_mismatch",
    "recipient_mismatch",
}
_PEER_REFUSALS = {
    "enrollment_mismatch",
    "message_fenced",
    "receiver_state_unavailable",
    "replay_capacity_exhausted",
    "sender_replay_capacity_exhausted",
    "sender_concurrency_exhausted",
}


class ProtectedChannelError(RuntimeError):
    """A protected request failed with a stable code and no fallback."""

    def __init__(self, code: str):
        self.code = code if code in _ERRORS else "transport_protocol_error"
        super().__init__(_ERRORS[self.code])


@dataclass(frozen=True)
class ProtectedTransportEvidence:
    """Local observation of the TLS session for one protected exchange."""

    direction: Literal["inbound", "outbound"]
    protocol: str
    key_exchange_group: str
    cipher_suite: str
    alpn: str
    handshake: str
    peer_leaf_public_key: str

    def to_cyclonedx(self) -> dict:
        """Export the observed cryptography as an unsigned CycloneDX 1.6 CBOM."""
        aead, digest = _TLS_CIPHER_ALGORITHMS[self.cipher_suite]
        algorithms = (
            (self.key_exchange_group, "key-agree"),
            (self.peer_leaf_public_key, "signature"),
            (aead, "ae"),
            (digest, "hash"),
        )
        components = [
            {
                "type": "cryptographic-asset",
                "name": name,
                "bom-ref": f"crypto:{name}",
                "cryptoProperties": {
                    "assetType": "algorithm",
                    "algorithmProperties": {"primitive": primitive},
                },
            }
            for name, primitive in algorithms
        ]
        components.append(
            {
                "type": "cryptographic-asset",
                "name": self.protocol,
                "bom-ref": "crypto:tls13",
                "cryptoProperties": {
                    "assetType": "protocol",
                    "protocolProperties": {
                        "type": "tls",
                        "version": "1.3",
                        "cipherSuites": [
                            {
                                "name": self.cipher_suite,
                                "algorithms": [f"crypto:{aead}", f"crypto:{digest}"],
                            }
                        ],
                        "cryptoRefArray": [
                            f"crypto:{self.key_exchange_group}",
                            f"crypto:{self.peer_leaf_public_key}",
                        ],
                    },
                },
            }
        )
        return {
            "bomFormat": "CycloneDX",
            "specVersion": "1.6",
            "version": 1,
            "properties": [
                {"name": "nexus:transport:record-kind", "value": "unsigned-local-observation"},
                {"name": "nexus:transport:profile", "value": PQ_PROFILE},
                {"name": "nexus:transport:direction", "value": self.direction},
                {"name": "nexus:transport:handshake", "value": self.handshake},
                {"name": "nexus:transport:alpn", "value": self.alpn},
            ],
            "components": components,
        }

    def to_cyclonedx_bytes(self) -> bytes:
        """Serialize once for storage and exact-byte digest verification."""
        return json.dumps(
            self.to_cyclonedx(), sort_keys=True, separators=(",", ":")
        ).encode("utf-8")


def _transport_evidence(
    data: object, direction: Literal["inbound", "outbound"]
) -> ProtectedTransportEvidence:
    profile_facts = {
        "direction": direction,
        "protocol": "TLS 1.3",
        "key_exchange_group": "X25519MLKEM768",
        "alpn": "http/1.1",
        "handshake": "full",
        "peer_leaf_public_key": "ML-DSA-65",
    }
    if (
        not isinstance(data, dict)
        or data.keys() != profile_facts.keys() | {"cipher_suite"}
        or any(data[key] != value for key, value in profile_facts.items())
        or not isinstance(data["cipher_suite"], str)
        or data["cipher_suite"] not in _TLS_CIPHER_ALGORITHMS
    ):
        raise ProtectedChannelError("transport_protocol_error")
    return ProtectedTransportEvidence(**data)


@dataclass(frozen=True)
class ProtectedExchange:
    """An A2A response paired with the sender's local transport observation."""

    response: dict = field(repr=False)
    transport_evidence: ProtectedTransportEvidence


@dataclass(frozen=True)
class ReceivedProtectedMessage:
    """Verified routing identity and the peer's application message."""

    sender_did: str
    workload_uri: str
    recipient_did: str
    message_id: str
    enrollment_revision: int
    body: dict
    transport_evidence: ProtectedTransportEvidence | None = None


@dataclass(frozen=True)
class ProtectedDeliveryResult:
    """The result of one addressed exchange, correlated by the local caller."""

    message_id: str | None
    recipient_did: str | None
    status: Literal["reply_received", "not_sent", "peer_refused", "outcome_unknown"]
    code: str | None = None
    response: dict | None = field(default=None, repr=False)
    transport_evidence: ProtectedTransportEvidence | None = None


@dataclass(frozen=True)
class ProtectedAdmission:
    """The authenticated receiver's admission result for one sender-owned message ID."""

    message_id: str
    recipient_did: str
    admission: Literal["not_recorded", "admitted", "fenced"]
    enrollment_revision: int


@dataclass(frozen=True)
class ProtectedRouteCheck:
    """An authenticated readiness observation for an enrolled route."""

    probe_id: str
    recipient_did: str
    enrollment_revision: int
    transport_evidence: ProtectedTransportEvidence


def run_protected_handler(handler: Callable[[ReceivedProtectedMessage], dict]) -> None:
    """Run one message using the private stdin/stdout of the native receiver's child."""
    payload = sys.stdin.buffer.read(_MAX_IPC_BYTES + 1)
    if len(payload) > _MAX_IPC_BYTES:
        raise ProtectedChannelError("message_too_large")
    try:
        envelope = json.loads(payload)
    except (ValueError, RecursionError):
        raise ProtectedChannelError("invalid_message") from None
    if not isinstance(envelope, dict) or envelope.get("profile") != PQ_PROFILE:
        raise ProtectedChannelError("invalid_message")
    fields = ("sender_did", "workload_uri", "recipient_did", "message_id")
    identities = {field: envelope.get(field) for field in fields}
    if any(not isinstance(value, str) or not value for value in identities.values()):
        raise ProtectedChannelError("invalid_message")
    revision = envelope.get("enrollment_revision")
    if type(revision) is not int or revision < 1:
        raise ProtectedChannelError("invalid_message")
    body = envelope.get("body")
    if not isinstance(body, dict):
        raise ProtectedChannelError("invalid_message")

    evidence = (
        _transport_evidence(envelope["transport_evidence"], "inbound")
        if "transport_evidence" in envelope
        else None
    )
    reply = handler(
        ReceivedProtectedMessage(
            **identities, enrollment_revision=revision, body=body, transport_evidence=evidence
        )
    )
    if not isinstance(reply, dict):
        raise ProtectedChannelError("response_rejected")
    result = json.dumps(reply, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode(
        "utf-8"
    )
    if len(result) > _MAX_HANDLER_REPLY_BYTES:
        raise ProtectedChannelError("response_rejected")
    sys.stdout.buffer.write(result)
    sys.stdout.buffer.flush()


def _validate_identity(agent_did: str, workload_uri: str) -> None:
    parsed = urlsplit(workload_uri)
    if (
        not agent_did.startswith("did:")
        or parsed.scheme != "spiffe"
        or not parsed.netloc
        or parsed.hostname != parsed.netloc
        or parsed.path in ("", "/")
        or parsed.query
        or parsed.fragment
        or parsed.geturl() != workload_uri
    ):
        raise ValueError("An enrollment requires a DID and a canonical workload URI")


def _validate_paths(*paths: Path) -> None:
    if any(not path.is_absolute() for path in paths):
        raise ValueError("Transport executable and credential paths must be absolute")


@dataclass(frozen=True)
class WorkloadCredentials:
    agent_did: str
    workload_uri: str
    certificate_chain: Path
    private_key: Path

    def __post_init__(self) -> None:
        _validate_identity(self.agent_did, self.workload_uri)
        _validate_paths(self.certificate_chain, self.private_key)


@dataclass(frozen=True)
class EnrolledAgentPeer:
    agent_did: str
    workload_uri: str
    endpoint: str
    trust_bundle: Path
    profile: str = PQ_PROFILE

    def __post_init__(self) -> None:
        _validate_identity(self.agent_did, self.workload_uri)
        _validate_paths(self.trust_bundle)
        url = urlsplit(self.endpoint)
        if (
            self.profile != PQ_PROFILE
            or url.scheme != "https"
            or not url.hostname
            or url.port == 0
            or url.username is not None
            or url.query
            or url.fragment
            or not url.path
            or url.geturl() != self.endpoint
        ):
            raise ValueError(
                "An enrolled peer requires a supported profile and a fixed HTTPS endpoint"
            )


class PostQuantumAgentChannel:
    """Send A2A messages through an operator-selected local TLS executable."""

    def __init__(
        self,
        executable: Path,
        local: WorkloadCredentials | None = None,
        peers: Mapping[str, EnrolledAgentPeer] | None = None,
        *,
        sender_config: Path | None = None,
        timeout: float = 15.0,
    ):
        _validate_paths(executable)
        if sender_config is not None:
            _validate_paths(sender_config)
            if local is not None or peers is not None:
                raise ValueError("A sender configuration owns credentials and peer routes")
        elif local is None or peers is None:
            raise ValueError(
                "Provide a sender configuration or explicit static credentials and peers"
            )
        if not math.isfinite(timeout) or not 0 < timeout <= 120:
            raise ValueError("Timeout must be greater than zero and at most 120 seconds")
        self._executable = executable
        self._local = local
        self._peers = dict(peers) if peers is not None else {}
        self._sender_config = sender_config
        self._timeout = timeout

    async def send_task(self, envelope: dict, peer_name: str) -> dict:
        return await self._send(self._prepare(envelope, peer_name))

    async def send_task_with_evidence(self, envelope: dict, peer_name: str) -> ProtectedExchange:
        """Send a task and capture what the local transport negotiated."""
        return await self._send_with_evidence(self._prepare(envelope, peer_name))

    async def _send_with_evidence(self, request: dict) -> ProtectedExchange:
        request["collect_evidence"] = True
        result = await self._exchange_result(request)
        response = self._task_response(result["body"])
        evidence = _transport_evidence(result.get("transport_evidence"), "outbound")
        return ProtectedExchange(response, evidence)

    async def check_admission(self, envelope: dict, peer_name: str) -> ProtectedAdmission:
        """Check admission using the original sender, recipient, and message ID."""
        return await self._reconcile(envelope, peer_name, "check_admission")

    async def check_route(
        self, peer_name: str, *, sender_did: str, recipient_did: str
    ) -> ProtectedRouteCheck:
        """Check the protected path with a fresh admission query and no task content."""
        envelope = {
            "sender": {"agent_did": sender_did},
            "recipient": {"agent_did": recipient_did},
            "message_id": str(uuid4()),
        }
        request = self._prepare(envelope, peer_name, operation="check_admission")
        request["collect_evidence"] = True
        result = await self._exchange_result(request)
        admission = self._admission_response(request, result["body"])
        if admission.admission != "not_recorded":
            raise ProtectedChannelError("response_rejected")
        evidence = _transport_evidence(result.get("transport_evidence"), "outbound")
        return ProtectedRouteCheck(
            admission.message_id, admission.recipient_did, admission.enrollment_revision, evidence
        )

    async def fence_admission(self, envelope: dict, peer_name: str) -> ProtectedAdmission:
        """Block future admission of the original ID if no admission was recorded."""
        return await self._reconcile(envelope, peer_name, "fence_admission")

    async def send_tasks(
        self,
        deliveries: Mapping[str, dict],
        *,
        concurrency: int = 4,
        queue_timeout: float = 15.0,
        collect_evidence: bool = False,
    ) -> dict[str, ProtectedDeliveryResult]:
        """Send one explicit envelope per named peer and report each outcome."""
        if not 1 <= len(deliveries) <= _MAX_BATCH_RECIPIENTS:
            raise ValueError(f"A batch requires 1 to {_MAX_BATCH_RECIPIENTS} recipients")
        if type(concurrency) is not int or not 1 <= concurrency <= _MAX_BATCH_CONCURRENCY:
            raise ValueError(f"Concurrency must be 1 to {_MAX_BATCH_CONCURRENCY}")
        if not math.isfinite(queue_timeout) or not 0 < queue_timeout <= 120:
            raise ValueError("Queue timeout must be greater than zero and at most 120 seconds")

        requests = {}
        results = {}
        message_ids = set()
        recipients = set()
        for name, envelope in deliveries.items():
            if not isinstance(name, str) or not name:
                raise ValueError("A batch requires nonempty named peers")
            peer = self._peers.get(name)
            recipient = peer.agent_did if peer else None
            message_id = envelope.get("message_id") if isinstance(envelope, Mapping) else None
            result = ProtectedDeliveryResult(
                message_id if isinstance(message_id, str) and message_id else None,
                recipient,
                "not_sent",
            )
            try:
                requests[name] = self._prepare(envelope, name)
            except ProtectedChannelError as error:
                results[name] = replace(result, code=error.code)
                continue
            if self._sender_config is not None:
                recipient = requests[name]["body"]["message"]["metadata"]["nexusRecipientDID"]
                result = replace(result, recipient_did=recipient)
            if message_id in message_ids:
                raise ValueError("A batch requires unique message IDs")
            if recipient in recipients:
                raise ValueError("A batch permits only one delivery per enrolled recipient DID")
            message_ids.add(message_id)
            recipients.add(recipient)
            results[name] = result

        slots = asyncio.Semaphore(concurrency)
        clock = asyncio.get_running_loop().time
        deadline = clock() + queue_timeout

        async def deliver(name: str, request: dict) -> None:
            result = results[name]
            try:
                await asyncio.wait_for(slots.acquire(), max(0.0, deadline - clock()))
            except asyncio.TimeoutError:
                results[name] = replace(result, code="delivery_queue_expired")
                return
            try:
                if clock() >= deadline:
                    results[name] = replace(result, code="delivery_queue_expired")
                    return
                if collect_evidence:
                    exchange = await self._send_with_evidence(request)
                    response, evidence = exchange.response, exchange.transport_evidence
                else:
                    response, evidence = await self._send(request), None
                results[name] = replace(
                    result, status="reply_received", response=response, transport_evidence=evidence
                )
            except ProtectedChannelError as error:
                if error.code in _NOT_SENT:
                    status = "not_sent"
                elif error.code in _PEER_REFUSALS:
                    status = "peer_refused"
                else:
                    status = "outcome_unknown"
                results[name] = replace(result, status=status, code=error.code)
            finally:
                slots.release()

        pending = [
            asyncio.create_task(deliver(name, request)) for name, request in requests.items()
        ]
        try:
            await asyncio.gather(*pending)
        finally:
            for task in pending:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
        return results

    def _prepare(self, envelope: dict, peer_name: str, *, operation: str = "send_message") -> dict:
        peer = self._peers.get(peer_name)
        if self._sender_config is None and peer is None:
            raise ProtectedChannelError("peer_not_enrolled")
        if not isinstance(envelope, Mapping):
            raise ProtectedChannelError("invalid_message")
        sender = envelope.get("sender")
        recipient = envelope.get("recipient")
        sender_did = sender.get("agent_did") if isinstance(sender, Mapping) else None
        recipient_did = recipient.get("agent_did") if isinstance(recipient, Mapping) else None
        if (
            not isinstance(sender_did, str)
            or not sender_did
            or (self._local is not None and sender_did != self._local.agent_did)
        ):
            raise ProtectedChannelError("sender_mismatch")
        if (
            not isinstance(recipient_did, str)
            or not recipient_did
            or (peer is not None and recipient_did != peer.agent_did)
        ):
            raise ProtectedChannelError("recipient_mismatch")
        message_id = envelope.get("message_id")
        if not isinstance(message_id, str) or not message_id:
            raise ProtectedChannelError("invalid_message")

        metadata = {"nexusSenderDID": sender_did, "nexusRecipientDID": recipient_did}
        if operation == "send_message":
            body = self._message_body(envelope, message_id, metadata)
            request = {"profile": PQ_PROFILE, "body": body}
        else:
            body = {"profile": PQ_PROFILE, "messageId": message_id, **metadata}
            request = {"profile": PQ_PROFILE, "operation": operation, "body": body}
        if self._sender_config is not None:
            return {**request, "peer_name": peer_name}
        return {
            **request,
            "endpoint": peer.endpoint,
            "peer_uri": peer.workload_uri,
            "trust_bundle": str(peer.trust_bundle),
            "local_uri": self._local.workload_uri,
            "certificate_chain": str(self._local.certificate_chain),
            "private_key": str(self._local.private_key),
        }

    @staticmethod
    def _message_body(envelope: dict, message_id: str, metadata: dict) -> dict:
        content = envelope.get("content")
        goal = content.get("goal") if isinstance(content, Mapping) else None
        if not isinstance(goal, str):
            raise ProtectedChannelError("invalid_message")
        for key, envelope_field in (
            ("nexusThreadId", "thread_id"),
            ("nexusTaskId", "task_id"),
            ("nexusParentMessageId", "parent_message_id"),
        ):
            if isinstance(value := envelope.get(envelope_field), str) and value:
                metadata[key] = value
        return {
            "message": {
                "messageId": message_id,
                "role": "ROLE_USER",
                "parts": [{"text": goal}],
                "metadata": metadata,
            },
        }

    async def _send(self, request: dict) -> dict:
        return self._task_response(await self._exchange_body(request))

    @staticmethod
    def _task_response(body: dict) -> dict:
        if ("task" in body) == ("message" in body):
            raise ProtectedChannelError("response_rejected")
        item, key = (body["task"], "id") if "task" in body else (body["message"], "messageId")
        if not isinstance(item, dict) or not isinstance(item.get(key), str) or not item[key]:
            raise ProtectedChannelError("response_rejected")
        return body

    async def _reconcile(
        self, envelope: dict, peer_name: str, operation: str
    ) -> ProtectedAdmission:
        request = self._prepare(envelope, peer_name, operation=operation)
        return self._admission_response(request, await self._exchange_body(request))

    @staticmethod
    def _admission_response(request: dict, body: dict) -> ProtectedAdmission:
        expected = request["body"]
        if any(body.get(key) != value for key, value in expected.items()):
            raise ProtectedChannelError("response_rejected")
        admission = body.get("admission")
        revision = body.get("enrollmentRevision")
        if (
            admission not in ("not_recorded", "admitted", "fenced")
            or (request["operation"] == "fence_admission" and admission == "not_recorded")
            or type(revision) is not int
            or not 0 < revision < 2**64
        ):
            raise ProtectedChannelError("response_rejected")
        return ProtectedAdmission(
            expected["messageId"], expected["nexusRecipientDID"], admission, revision
        )

    async def _exchange_body(self, request: dict) -> dict:
        return (await self._exchange_result(request))["body"]

    async def _exchange_result(self, request: dict) -> dict:
        result = await self._exchange(request)
        if result.get("status") == "rejected":
            code = result.get("code")
            raise ProtectedChannelError(
                code if isinstance(code, str) else "transport_protocol_error"
            )
        if (
            result.get("status") != "ok"
            or result.get("profile") != request["profile"]
            or not isinstance(result.get("body"), dict)
        ):
            raise ProtectedChannelError("transport_protocol_error")
        return result

    async def _exchange(self, request: dict) -> dict:
        encoded = json.dumps(request, ensure_ascii=True, separators=(",", ":")).encode("utf-8")
        if len(encoded) > _MAX_IPC_BYTES:
            raise ProtectedChannelError("message_too_large")
        arguments = ("send", str(self._sender_config)) if self._sender_config is not None else ()
        try:
            process = await asyncio.create_subprocess_exec(
                str(self._executable),
                *arguments,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
            )
        except (OSError, NotImplementedError):
            raise ProtectedChannelError("transport_unavailable") from None

        async def transfer() -> bytes:
            async def write_request() -> None:
                try:
                    process.stdin.write(encoded)
                    await process.stdin.drain()
                except (BrokenPipeError, ConnectionResetError):
                    pass
                finally:
                    process.stdin.close()

            writer = asyncio.create_task(write_request())
            try:
                try:
                    await process.stdout.readexactly(_MAX_IPC_BYTES + 1)
                except asyncio.IncompleteReadError as ended:
                    await writer
                    if await process.wait() != 0:
                        raise ProtectedChannelError("transport_protocol_error") from None
                    return ended.partial
                raise ProtectedChannelError("transport_protocol_error")
            finally:
                if not writer.done():
                    writer.cancel()
                    await asyncio.gather(writer, return_exceptions=True)

        try:
            output = await asyncio.wait_for(transfer(), self._timeout)
        except asyncio.TimeoutError:
            raise ProtectedChannelError("transport_timeout") from None
        finally:
            if process.returncode is None:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
                while await process.stdout.read(65536):
                    pass
                await process.wait()
        try:
            result = json.loads(output)
        except (ValueError, RecursionError):
            raise ProtectedChannelError("transport_protocol_error") from None
        if not isinstance(result, dict):
            raise ProtectedChannelError("transport_protocol_error")
        return result
