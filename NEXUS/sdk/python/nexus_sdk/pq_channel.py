"""Explicit, enrolled routes for the Post-Quantum Agent Channel."""

from __future__ import annotations

import asyncio
import json
import math
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

PQ_PROFILE = "nexus-a2a-pq/1"
_MAX_IPC_BYTES = 2 * 1024 * 1024
_MAX_HANDLER_REPLY_BYTES = 1024 * 1024

_ERRORS = {
    "peer_not_enrolled": "Enroll the peer before sending a protected task.",
    "sender_mismatch": "The message sender does not match the local enrollment.",
    "recipient_mismatch": "The message recipient does not match the selected peer.",
    "invalid_message": "A protected task requires a message ID and a text goal.",
    "invalid_configuration": "Check the transport profile, endpoint and credential paths.",
    "message_too_large": "The protected task exceeds the configured byte limit.",
    "transport_unavailable": "Check that the configured transport executable is installed.",
    "transport_timeout": "The protected exchange timed out. Resolve task status before retrying.",
    "handshake_rejected": "The peer did not establish the required hybrid TLS and workload identity.",
    "enrollment_changed": "The receiving endpoint reported that the peer no longer qualified under its current enrollment.",
    "enrollment_mismatch": "The receiving endpoint rejected the message identities against its enrollment.",
    "enrollment_unavailable": "The receiving endpoint could not establish fresh enrollment.",
    "message_already_admitted": "The receiver admitted this message ID previously. Check the existing task before taking further action.",
    "handler_failed": "The receiver's handler failed after admission. Check the existing task before taking further action.",
    "handler_timeout": "The receiver's handler timed out after admission. Check the existing task before taking further action.",
    "receiver_state_unavailable": "The receiver could not verify or persist its admission state.",
    "replay_capacity_exhausted": "The receiver's admission store reached capacity. Contact the receiver operator.",
    "peer_unreachable": "The enrolled HTTPS endpoint could not be reached.",
    "response_rejected": "The enrolled peer returned an unsupported or unsuccessful A2A response.",
    "transport_protocol_error": "The local transport returned an invalid or oversized result.",
}


class ProtectedChannelError(RuntimeError):
    """A protected request failed with a stable code and no fallback."""

    def __init__(self, code: str):
        self.code = code if code in _ERRORS else "transport_protocol_error"
        super().__init__(_ERRORS[self.code])


@dataclass(frozen=True)
class ReceivedProtectedMessage:
    """Verified routing identity and the peer's application message."""

    sender_did: str
    workload_uri: str
    recipient_did: str
    message_id: str
    enrollment_revision: int
    body: dict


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

    reply = handler(ReceivedProtectedMessage(**identities, enrollment_revision=revision, body=body))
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
        local: WorkloadCredentials,
        peers: Mapping[str, EnrolledAgentPeer],
        *,
        timeout: float = 15.0,
    ):
        _validate_paths(executable)
        if not math.isfinite(timeout) or not 0 < timeout <= 120:
            raise ValueError("Timeout must be greater than zero and at most 120 seconds")
        self._executable = executable
        self._local = local
        self._peers = dict(peers)
        self._timeout = timeout

    async def send_task(self, envelope: dict, peer_name: str) -> dict:
        peer = self._peers.get(peer_name)
        if peer is None:
            raise ProtectedChannelError("peer_not_enrolled")
        sender = envelope.get("sender")
        recipient = envelope.get("recipient")
        if not isinstance(sender, Mapping) or sender.get("agent_did") != self._local.agent_did:
            raise ProtectedChannelError("sender_mismatch")
        if not isinstance(recipient, Mapping) or recipient.get("agent_did") != peer.agent_did:
            raise ProtectedChannelError("recipient_mismatch")
        message_id = envelope.get("message_id")
        content = envelope.get("content")
        goal = content.get("goal") if isinstance(content, Mapping) else None
        if not isinstance(message_id, str) or not message_id or not isinstance(goal, str):
            raise ProtectedChannelError("invalid_message")

        metadata = {"nexusSenderDID": self._local.agent_did, "nexusRecipientDID": peer.agent_did}
        for key, field in (
            ("nexusThreadId", "thread_id"),
            ("nexusTaskId", "task_id"),
            ("nexusParentMessageId", "parent_message_id"),
        ):
            if isinstance(value := envelope.get(field), str) and value:
                metadata[key] = value
        result = await self._exchange(
            {
                "profile": peer.profile,
                "endpoint": peer.endpoint,
                "peer_uri": peer.workload_uri,
                "trust_bundle": str(peer.trust_bundle),
                "local_uri": self._local.workload_uri,
                "certificate_chain": str(self._local.certificate_chain),
                "private_key": str(self._local.private_key),
                "body": {
                    "message": {
                        "messageId": message_id,
                        "role": "ROLE_AGENT",
                        "parts": [{"text": goal}],
                        "metadata": metadata,
                    }
                },
            }
        )
        if result.get("status") == "rejected":
            code = result.get("code")
            raise ProtectedChannelError(
                code if isinstance(code, str) else "transport_protocol_error"
            )
        if (
            result.get("status") != "ok"
            or result.get("profile") != peer.profile
            or not isinstance(result.get("body"), dict)
        ):
            raise ProtectedChannelError("transport_protocol_error")
        return result["body"]

    async def _exchange(self, request: dict) -> dict:
        encoded = json.dumps(request, ensure_ascii=True, separators=(",", ":")).encode("utf-8")
        if len(encoded) > _MAX_IPC_BYTES:
            raise ProtectedChannelError("message_too_large")
        try:
            process = await asyncio.create_subprocess_exec(
                str(self._executable),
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
