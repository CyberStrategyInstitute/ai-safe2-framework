"""Wire tests with a stock OpenSSL peer and the built NEXUS transport."""

import asyncio
import json
import os
import socket
import ssl
import subprocess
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
    root, root_key = directory / "root.pem", directory / "root-key.pem"

    def command(*args):
        subprocess.run([openssl, *args], check=True, capture_output=True, timeout=15)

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
        "/CN=NEXUS test root",
        "-out",
        root,
        "-keyout",
        root_key,
        "-addext",
        "basicConstraints=critical,CA:TRUE",
        "-addext",
        "keyUsage=critical,keyCertSign",
    )

    def issue(name, uri, usage, serial):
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
            root,
            "-CAkey",
            root_key,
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
    )


@pytest.mark.parametrize(
    "case", ["hybrid", "classical_only", "tls_1_2", "wrong_uri", "no_client_auth"]
)
def test_sdk_and_native_transport_at_receiving_sink(tls_fixture, case):
    transport, root, local, remote = tls_fixture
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
