"""Wire tests with a stock OpenSSL peer and the built NEXUS transport."""

import asyncio
import json
import os
import socket
import ssl
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from nexus_sdk.bridges import NEXUSAIBridge
from nexus_sdk.pq_channel import (
    EnrolledAgentPeer,
    PostQuantumAgentChannel,
    ProtectedChannelError,
    WorkloadCredentials,
)

_SERVER_URI = "spiffe://peer.example/agents/receiver"
_CLIENT_URI = "spiffe://local.example/agents/sender"
_PARTNER_URI = "spiffe://partner.example/agents/worker"


@pytest.fixture(scope="module")
def tls_fixture(tmp_path_factory):
    transport_path = os.environ.get("NEXUS_PQ_TEST_TRANSPORT")
    openssl_path = os.environ.get("NEXUS_PQ_TEST_OPENSSL")
    if not transport_path or not openssl_path:
        pytest.skip("set NEXUS_PQ_TEST_TRANSPORT and NEXUS_PQ_TEST_OPENSSL to run wire tests")
    if not hasattr(ssl.SSLContext, "set_groups"):
        pytest.skip("the OpenSSL peer fixture requires Python 3.15 TLS group controls")
    transport = Path(transport_path).resolve(strict=True)
    openssl = Path(openssl_path).resolve(strict=True)
    directory = tmp_path_factory.mktemp("pq-wire")

    def command(*args):
        subprocess.run([openssl, *args], check=True, capture_output=True, timeout=15)

    def authority(name):
        cert, key = directory / f"{name}.pem", directory / f"{name}-key.pem"
        command(
            "req",
            "-new",
            "-x509",
            "-newkey",
            "ML-DSA-65",
            "-noenc",
            "-days",
            "1",
            "-subj",
            f"/CN=NEXUS {name}",
            "-out",
            cert,
            "-keyout",
            key,
            "-addext",
            "basicConstraints=critical,CA:TRUE",
            "-addext",
            "keyUsage=critical,keyCertSign",
        )
        return cert, key

    root, root_key = authority("test-root")
    partner_root, partner_key = authority("partner-root")

    def issue(name, uri, usage, serial, issuer=(root, root_key)):
        cert, key = directory / f"{name}.pem", directory / f"{name}-key.pem"
        csr, ext = directory / f"{name}.csr", directory / f"{name}.ext"
        ext.write_text(
            f"basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\n"
            f"extendedKeyUsage={usage}\nsubjectAltName=DNS:localhost,IP:127.0.0.1,URI:{uri}\n",
            encoding="ascii",
        )
        command(
            "req",
            "-new",
            "-newkey",
            "ML-DSA-65",
            "-noenc",
            "-subj",
            f"/CN={name}",
            "-out",
            csr,
            "-keyout",
            key,
        )
        command(
            "x509",
            "-req",
            "-in",
            csr,
            "-CA",
            issuer[0],
            "-CAkey",
            issuer[1],
            "-set_serial",
            serial,
            "-days",
            "1",
            "-extfile",
            ext,
            "-out",
            cert,
        )
        return cert, key

    return (
        transport,
        root,
        issue("sender", _CLIENT_URI, "clientAuth", "1"),
        issue("receiver", _SERVER_URI, "serverAuth", "2"),
        partner_root,
        issue("partner", _PARTNER_URI, "clientAuth", "3", (partner_root, partner_key)),
        issue("wrong-issuer", _CLIENT_URI, "clientAuth", "4", (partner_root, partner_key)),
    )


@pytest.mark.parametrize(
    "case", ["hybrid", "classical_only", "tls_1_2", "wrong_uri", "no_client_auth"]
)
def test_sdk_and_native_transport_at_receiving_sink(tls_fixture, case):
    transport, root, local, remote, *_ = tls_fixture
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = context.maximum_version = (
        ssl.TLSVersion.TLSv1_2 if case == "tls_1_2" else ssl.TLSVersion.TLSv1_3
    )
    context.set_groups("X25519" if case in {"classical_only", "tls_1_2"} else "X25519MLKEM768")
    context.set_client_sigalgs("mldsa65")
    context.set_server_sigalgs("mldsa65")
    context.set_alpn_protocols(["http/1.1"])
    context.num_tickets = 0
    context.load_cert_chain(*remote)
    context.load_verify_locations(cafile=root)
    context.verify_mode = ssl.CERT_NONE if case == "no_client_auth" else ssl.CERT_REQUIRED
    attempted = []

    def accept_one(listener):
        connection, _ = listener.accept()
        with connection:
            connection.settimeout(5)
            try:
                tls = context.wrap_socket(connection, server_side=True)
            except ssl.SSLError:
                return None
            with tls, tls.makefile("rb") as reader:
                line = reader.readline()
                if not line:
                    return None
                attempted.append(line)
                headers = {}
                while (header := reader.readline()).strip():
                    name, value = header.split(b":", 1)
                    headers[name.lower()] = value.strip()
                payload = reader.read(int(headers[b"content-length"]))
                response = b'{"message":{"messageId":"wire-reply"}}'
                tls.sendall(
                    b"HTTP/1.1 200 OK\r\nContent-Type: application/a2a+json\r\nConnection: close\r\n"
                    + f"Content-Length: {len(response)}\r\n\r\n".encode("ascii")
                    + response
                )
                return line, headers, json.loads(payload), tls.group(), tls.getpeercert(True)

    envelope = {
        "sender": {"agent_did": "did:nexus:sender"},
        "recipient": {"agent_did": "did:nexus:receiver"},
        "message_id": "wire-test",
        "content": {"goal": "Synthetic test payload"},
    }
    with socket.socket() as listener, ThreadPoolExecutor(max_workers=1) as pool:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(10)
        port = listener.getsockname()[1]
        sink = pool.submit(accept_one, listener)
        channel = PostQuantumAgentChannel(
            transport,
            WorkloadCredentials("did:nexus:sender", _CLIENT_URI, *local),
            {
                "receiver": EnrolledAgentPeer(
                    "did:nexus:receiver",
                    _SERVER_URI + "/wrong" if case == "wrong_uri" else _SERVER_URI,
                    f"https://127.0.0.1:{port}/message:send",
                    root,
                )
            },
            timeout=8,
        )
        task = NEXUSAIBridge().send_protected_task(envelope, "receiver", channel)
        if case != "hybrid":
            with pytest.raises(ProtectedChannelError) as error:
                asyncio.run(task)
            assert error.value.code == "handshake_rejected"
            assert sink.result(timeout=6) is None and not attempted
            return
        response = asyncio.run(task)
        line, headers, payload, group, client = sink.result(timeout=6)
        assert response["message"]["messageId"] == "wire-reply"
        assert line.strip() == b"POST /message:send HTTP/1.1"
        assert headers[b"a2a-version"] == b"1.0"
        assert payload["message"]["parts"] == [{"text": "Synthetic test payload"}]
        assert group.lower() == "x25519mlkem768"
        assert client == ssl.PEM_cert_to_DER_cert(local[0].read_text(encoding="ascii"))


def test_native_sender_rejects_oversized_body_before_connect(tls_fixture):
    transport, root, local, *_ = tls_fixture
    with socket.socket() as unused_endpoint:
        unused_endpoint.bind(("127.0.0.1", 0))
        port = unused_endpoint.getsockname()[1]
        channel = PostQuantumAgentChannel(
            transport,
            WorkloadCredentials("did:nexus:sender", _CLIENT_URI, *local),
            {
                "receiver": EnrolledAgentPeer(
                    "did:nexus:receiver",
                    _SERVER_URI,
                    f"https://127.0.0.1:{port}/message:send",
                    root,
                )
            },
            timeout=8,
        )
        message = {
            "sender": {"agent_did": "did:nexus:sender"},
            "recipient": {"agent_did": "did:nexus:receiver"},
            "message_id": "oversized",
            "content": {"goal": "x" * (1024 * 1024)},
        }
        with pytest.raises(ProtectedChannelError) as error:
            asyncio.run(channel.send_task(message, "receiver"))
        assert error.value.code == "message_too_large"


@pytest.mark.parametrize(
    "case",
    [
        "two_enrolled_domains",
        "independent_peer",
        "wrong_issuer",
        "wrong_sender",
        "wrong_recipient",
        "no_client_cert",
        "classical_only",
        "tls_1_2",
    ],
)
def test_native_receiver_dispatches_only_authenticated_enrollments(tls_fixture, tmp_path, case):
    transport, root, sender, receiver, partner_root, partner, wrong_issuer = tls_fixture
    sink = tmp_path / "calls.jsonl"
    handler = tmp_path / "handler.py"
    handler.write_text(
        "import json, sys\n"
        "from pathlib import Path\n"
        "from nexus_sdk.pq_channel import run_protected_handler\n"
        "def handle(envelope):\n"
        "    with Path(sys.argv[1]).open('a', encoding='utf-8') as calls:\n"
        "        print(json.dumps([envelope.sender_did, envelope.workload_uri, envelope.message_id]), file=calls)\n"
        "    return {'message': {'messageId': envelope.message_id + '-reply'}}\n"
        "run_protected_handler(handle)\n",
        encoding="utf-8",
    )
    config = tmp_path / "receiver.json"
    config.write_text(
        json.dumps(
            {
                "profile": "nexus-a2a-pq/1",
                "listen": "127.0.0.1:0",
                "local_did": "did:nexus:receiver",
                "local_uri": _SERVER_URI,
                "certificate_chain": str(receiver[0]),
                "private_key": str(receiver[1]),
                "peers": [
                    {
                        "agent_did": "did:nexus:sender",
                        "workload_uri": _CLIENT_URI,
                        "trust_bundle": str(root),
                    },
                    {
                        "agent_did": "did:nexus:partner",
                        "workload_uri": _PARTNER_URI,
                        "trust_bundle": str(partner_root),
                    },
                ],
                "handler": {"executable": sys.executable, "args": [str(handler), str(sink)]},
            }
        ),
        encoding="utf-8",
    )

    with (
        subprocess.Popen(
            [transport, "serve", config],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        ) as server,
        ThreadPoolExecutor(max_workers=1) as pool,
    ):
        try:
            readiness = json.loads(pool.submit(server.stdout.readline).result(timeout=8))
            assert readiness["status"] == "listening"
            host, port = readiness["address"].split(":")

            if case == "two_enrolled_domains":

                async def send(did, uri, credentials, message_id):
                    peer = EnrolledAgentPeer(
                        "did:nexus:receiver",
                        _SERVER_URI,
                        f"https://{host}:{port}/message:send",
                        root,
                    )
                    channel = PostQuantumAgentChannel(
                        transport,
                        WorkloadCredentials(did, uri, *credentials),
                        {"receiver": peer},
                        timeout=8,
                    )
                    return await NEXUSAIBridge().send_protected_task(
                        {
                            "sender": {"agent_did": did},
                            "recipient": {"agent_did": "did:nexus:receiver"},
                            "message_id": message_id,
                            "content": {"goal": "Synthetic request"},
                        },
                        "receiver",
                        channel,
                    )

                async def exchange():
                    return await asyncio.gather(
                        send("did:nexus:sender", _CLIENT_URI, sender, "local"),
                        send("did:nexus:partner", _PARTNER_URI, partner, "partner"),
                    )

                assert [item["message"]["messageId"] for item in asyncio.run(exchange())] == [
                    "local-reply",
                    "partner-reply",
                ]
                assert sorted(json.loads(line) for line in sink.read_text().splitlines()) == [
                    ["did:nexus:partner", _PARTNER_URI, "partner"],
                    ["did:nexus:sender", _CLIENT_URI, "local"],
                ]
                return

            context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            context.minimum_version = context.maximum_version = (
                ssl.TLSVersion.TLSv1_2 if case == "tls_1_2" else ssl.TLSVersion.TLSv1_3
            )
            context.set_groups(
                "X25519" if case in {"classical_only", "tls_1_2"} else "X25519MLKEM768"
            )
            context.set_alpn_protocols(["http/1.1"])
            context.load_verify_locations(cafile=root)
            if case != "no_client_cert":
                context.load_cert_chain(*(wrong_issuer if case == "wrong_issuer" else sender))
            body = json.dumps(
                {
                    "message": {
                        "role": "ROLE_AGENT",
                        "messageId": "independent",
                        "parts": [{"text": "Synthetic request"}],
                        "metadata": {
                            "nexusSenderDID": "did:nexus:partner"
                            if case == "wrong_sender"
                            else "did:nexus:sender",
                            "nexusRecipientDID": "did:nexus:partner"
                            if case == "wrong_recipient"
                            else "did:nexus:receiver",
                        },
                    }
                }
            ).encode()

            def request():
                with socket.create_connection((host, int(port)), timeout=5) as raw:
                    with context.wrap_socket(raw, server_hostname=host) as connection:
                        connection.sendall(
                            b"POST /message:send HTTP/1.1\r\nHost: localhost\r\n"
                            b"A2A-Version: 1.0\r\nContent-Type: application/a2a+json\r\n"
                            + f"Content-Length: {len(body)}\r\n\r\n".encode()
                            + body
                        )
                        with connection.makefile("rb") as response:
                            return response.read()

            if case == "independent_peer":
                status_and_headers, reply = request().split(b"\r\n\r\n", 1)
                assert status_and_headers.startswith(b"HTTP/1.1 200 ")
                assert json.loads(reply)["message"]["messageId"] == "independent-reply"
                assert [json.loads(line) for line in sink.read_text().splitlines()] == [
                    ["did:nexus:sender", _CLIENT_URI, "independent"]
                ]
                return
            if case in {"wrong_sender", "wrong_recipient"}:
                status_and_headers, reply = request().split(b"\r\n\r\n", 1)
                assert status_and_headers.startswith(b"HTTP/1.1 403 ")
                assert json.loads(reply)["code"] == "enrollment_mismatch"
            else:
                try:
                    reply = request()
                except (ssl.SSLError, ConnectionResetError):
                    reply = b""
                assert not reply
            assert not sink.exists()
        finally:
            server.terminate()
            server.communicate(timeout=5)
