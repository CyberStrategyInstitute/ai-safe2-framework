"""Send and record inert NEXUS transport qualification messages."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import socket
import ssl
import sys
import time
from dataclasses import asdict
from http.client import HTTPException, HTTPResponse
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from nexus_sdk.pq_channel import (
    PQ_PROFILE,
    PostQuantumAgentChannel,
    ProtectedChannelError,
    run_protected_handler,
)

RECORD_FORMAT = "nexus-pq-qualification/1"
PROBE_TEXT = "NEXUS transport qualification"


class ProbeError(ValueError):
    """An inconclusive probe with an operator-facing code."""


def message_id(value: str) -> str:
    try:
        if str(UUID(value, version=4)) == value:
            return value
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("Use a canonical lowercase UUIDv4")


def leaf_pin(value: str) -> str:
    normalized = value.lower()
    if len(normalized) != 96 or any(char not in "0123456789abcdef" for char in normalized):
        raise argparse.ArgumentTypeError("Use the 96 hex digits of the SHA-384 leaf fingerprint")
    return normalized


def report(kind: str, probe_id: str | None, **fields) -> dict:
    return {
        "format": RECORD_FORMAT,
        "profile": PQ_PROFILE,
        "kind": kind,
        "message_id": probe_id,
        "observed_at_unix_ms": time.time_ns() // 1_000_000,
        **fields,
    }


def emit(kind: str, probe_id: str | None, **fields) -> None:
    print(json.dumps(report(kind, probe_id, **fields), sort_keys=True), flush=True)


def receive(args: argparse.Namespace) -> None:
    ledger = args.ledger.resolve(strict=True)
    if not ledger.is_dir():
        raise ValueError("The receiver ledger must be an existing private directory")

    def handle(envelope):
        message = envelope.body["message"]
        probe_id = message_id(envelope.message_id)
        if (
            message.get("parts") != [{"text": PROBE_TEXT}]
            or envelope.transport_evidence is None
        ):
            raise ValueError("Expected an inert qualification message and local TLS evidence")
        reply_id = str(uuid4())
        evidence = report(
            "receiver_dispatch",
            probe_id,
            sender_did=envelope.sender_did,
            recipient_did=envelope.recipient_did,
            enrollment_revision=envelope.enrollment_revision,
            reply_message_id=reply_id,
            transport=asdict(envelope.transport_evidence),
        )
        with (ledger / f"{uuid4()}.json").open("x", encoding="utf-8") as record:
            json.dump(evidence, record, sort_keys=True)
        return {
            "message": {
                "messageId": reply_id,
                "role": "ROLE_AGENT",
                "parts": [{"text": "Qualification message recorded"}],
                "metadata": {"nexusQualificationMessageId": probe_id},
            }
        }

    run_protected_handler(handle)


async def send(args: argparse.Namespace) -> int:
    channel = PostQuantumAgentChannel(args.transport, sender_config=args.sender_config)
    envelope = {
        "sender": {"agent_did": args.sender_did},
        "recipient": {"agent_did": args.recipient_did},
        "message_id": args.message_id,
        "content": {"goal": PROBE_TEXT},
    }
    participants = {"sender_did": args.sender_did, "recipient_did": args.recipient_did}
    try:
        result = await channel.send_task_with_evidence(envelope, args.peer)
    except ProtectedChannelError as error:
        emit("sender_error", args.message_id, code=error.code, **participants)
        return 2
    reply = result.response.get("message", {})
    metadata = reply.get("metadata")
    if not isinstance(metadata, dict) or metadata.get("nexusQualificationMessageId") != args.message_id:
        emit("probe_incomplete", args.message_id, code="probe_reply_mismatch", **participants)
        return 2
    emit(
        "sender_reply",
        args.message_id,
        reply_message_id=reply["messageId"],
        transport=asdict(result.transport_evidence),
        **participants,
    )
    return 0


async def check(args: argparse.Namespace) -> int:
    channel = PostQuantumAgentChannel(args.transport, sender_config=args.sender_config)
    try:
        result = await channel.check_route(
            args.peer, sender_did=args.sender_did, recipient_did=args.recipient_did
        )
    except ProtectedChannelError as error:
        emit("route_check_refused", None, code=error.code)
        return 2
    emit(
        "route_check_passed",
        result.probe_id,
        enrollment_revision=result.enrollment_revision,
        transport=asdict(result.transport_evidence),
    )
    return 0


def hold(args: argparse.Namespace) -> int:
    endpoint = urlsplit(args.endpoint)
    if (
        any(not 33 <= ord(char) <= 126 for char in args.endpoint)
        or endpoint.scheme != "https"
        or not endpoint.hostname
        or endpoint.port == 0
        or endpoint.username is not None
        or endpoint.path != "/message:send"
        or endpoint.query
        or endpoint.fragment
    ):
        raise ProbeError("invalid_test_endpoint")

    if not (
        hasattr(ssl.SSLContext, "set_groups")
        and hasattr(ssl.SSLContext, "set_server_sigalgs")
        and hasattr(ssl.SSLContext, "set_client_sigalgs")
        and hasattr(ssl.SSLSocket, "group")
    ):
        raise ProbeError("unsupported_tls_runtime")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_3
    context.set_groups("X25519MLKEM768")
    context.set_server_sigalgs("mldsa65")
    context.set_client_sigalgs("mldsa65")
    context.set_alpn_protocols(["http/1.1"])
    context.load_verify_locations(cafile=args.peer_roots)
    context.load_cert_chain(args.certificate, args.key)

    body = json.dumps({
        "message": {
            "role": "ROLE_USER",
            "messageId": args.message_id,
            "parts": [{"text": PROBE_TEXT}],
            "metadata": {
                "nexusSenderDID": args.sender_did,
                "nexusRecipientDID": args.recipient_did,
            },
        },
    }).encode("utf-8")
    headers = (
        f"POST /message:send HTTP/1.1\r\nHost: {endpoint.netloc}\r\n"
        "A2A-Version: 1.0\r\nContent-Type: application/a2a+json\r\n"
        f"Expect: 100-continue\r\nContent-Length: {len(body)}\r\n\r\n"
    ).encode("ascii")
    with (
        socket.create_connection((endpoint.hostname, endpoint.port or 443), timeout=5) as raw,
        context.wrap_socket(raw, server_hostname=endpoint.hostname) as conn,
    ):
        certificate = conn.getpeercert(binary_form=True)
        names = conn.getpeercert().get("subjectAltName", ())
        if (
            [value for kind, value in names if kind == "URI"] != [args.peer_uri]
            or hashlib.sha384(certificate).hexdigest() != args.peer_leaf_sha384
            or (conn.group() or "").lower() != "x25519mlkem768"
            or conn.selected_alpn_protocol() != "http/1.1"
        ):
            raise ProbeError("peer_tls_mismatch")
        conn.sendall(headers)
        with conn.makefile("rb") as response:
            if not response.readline(512).startswith(b"HTTP/1.1 100 ") or (
                response.readline(512) != b"\r\n"
            ):
                raise ProbeError("continue_response_missing")
        emit(
            "request_held",
            args.message_id,
            protocol=conn.version(),
            key_exchange_group=conn.group(),
            cipher_suite=conn.cipher()[0],
        )
        if sys.stdin.readline(16).strip() != "release":
            emit("probe_incomplete", args.message_id, code="release_missing")
            return 2
        conn.sendall(body)
        with HTTPResponse(conn) as response:
            response.begin()
            payload = response.read(4097)
            if len(payload) > 4096:
                raise ProbeError("probe_response_too_large")
            reply = json.loads(payload)
            code = reply.get("code") if isinstance(reply, dict) else None
            if response.status == 403 and code == "enrollment_changed":
                emit(
                    "held_request_refused", args.message_id, status=403, code=code,
                    sender_did=args.sender_did, recipient_did=args.recipient_did,
                )
                return 0
            emit("held_request_unexpected", args.message_id, status=response.status)
            return 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    receiver = commands.add_parser("receive", help="run as the isolated native receiver's handler")
    receiver.add_argument("--ledger", type=Path, required=True)
    sender = commands.add_parser("send", help="send an inert message through live enrollment")
    route = commands.add_parser("check", help="check a protected route without sending a task")
    for client in (sender, route):
        client.add_argument("--transport", type=Path, required=True)
        client.add_argument("--sender-config", type=Path, required=True)
        client.add_argument("--peer", required=True)
    held = commands.add_parser("hold", help="wait for release before sending a TLS request body")
    held.add_argument("--endpoint", required=True)
    held.add_argument("--peer-roots", type=Path, required=True)
    held.add_argument("--peer-uri", required=True)
    held.add_argument("--peer-leaf-sha384", type=leaf_pin, required=True)
    held.add_argument("--certificate", type=Path, required=True)
    held.add_argument("--key", type=Path, required=True)
    for client in (sender, held):
        client.add_argument("--message-id", type=message_id, required=True)
    for client in (sender, held, route):
        client.add_argument("--sender-did", required=True)
        client.add_argument("--recipient-did", required=True)
    args = parser.parse_args()
    try:
        if args.command == "receive":
            receive(args)
            return 0
        if args.command == "send":
            return asyncio.run(send(args))
        if args.command == "check":
            return asyncio.run(check(args))
        return hold(args)
    except (OSError, ValueError, HTTPException, argparse.ArgumentTypeError) as error:
        if args.command == "receive":
            print("Qualification handler rejected the request or could not record it", file=sys.stderr)
        else:
            code = str(error) if isinstance(error, ProbeError) else type(error).__name__
            emit("probe_incomplete", getattr(args, "message_id", None), code=code)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
