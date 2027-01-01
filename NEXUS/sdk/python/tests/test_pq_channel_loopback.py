"""Wire tests with a stock OpenSSL peer and the built NEXUS transport."""

import asyncio
import hashlib
import json
import os
import select
import socket
import sqlite3
import ssl
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing, contextmanager
from http.client import HTTPResponse
from pathlib import Path
from threading import Event
from uuid import uuid4

import pytest
from nexus_sdk.agbom import (
    AgBOMComponent,
    AgBOMComponentType,
    AgBOMManager,
    CryptoInventoryReference,
)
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
_CHAIN_CASES = (
    "pqc_intermediate", "ambiguous_uri", "dns_only", "different_issuer",
    "classical_leaf", "classical_intermediate", "extra_classical_cert",
)


def write_enrollment(path, revision, peers, *, valid_until=None):
    snapshot = {
        "revision": revision,
        "valid_until_unix": int(time.time()) + 120 if valid_until is None else valid_until,
        "peers": peers,
    }
    staged = path.with_suffix(".writing")
    staged.write_text(json.dumps(snapshot), encoding="utf-8")
    staged.replace(path)


def enroll(did, uri, root):
    return {"agent_did": did, "workload_uri": uri, "trust_bundle": str(root)}


def initialize_receiver_state(transport, config):
    subprocess.run([transport, "init-state", config], check=True, capture_output=True, timeout=8)


@pytest.fixture(scope="module")
def native_wire_pki_factory(tmp_path_factory):
    transport_path = os.environ.get("NEXUS_PQ_TEST_TRANSPORT")
    openssl_path = os.environ.get("NEXUS_PQ_TEST_OPENSSL")
    if not transport_path or not openssl_path:
        pytest.skip("set NEXUS_PQ_TEST_TRANSPORT and NEXUS_PQ_TEST_OPENSSL to run wire tests")
    transport = Path(transport_path).resolve(strict=True)
    openssl = Path(openssl_path).resolve(strict=True)
    directory = tmp_path_factory.mktemp("pq-wire")

    def command(*args):
        subprocess.run([openssl, *args], check=True, capture_output=True, timeout=15)

    def key_options(classical):
        if classical:
            return ("-newkey", "EC", "-pkeyopt", "ec_paramgen_curve:prime256v1")
        return ("-newkey", "ML-DSA-65")

    def authority(name, *, classical=False):
        cert, key = directory / f"{name}.pem", directory / f"{name}-key.pem"
        command(
            "req",
            "-new",
            "-x509",
            *key_options(classical),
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

    def issue(
        name, uri, usage, serial, issuer, *, classical=False, rsa=False, expired=False, ca=False, extra_uri=None
    ):
        cert, key = directory / f"{name}.pem", directory / f"{name}-key.pem"
        csr, ext = directory / f"{name}.csr", directory / f"{name}.ext"
        if ca:
            extensions = "basicConstraints=critical,CA:TRUE,pathlen:0\nkeyUsage=critical,keyCertSign\n"
        else:
            names = ["DNS:localhost", "IP:127.0.0.1"]
            names.extend(f"URI:{value}" for value in (uri, extra_uri) if value is not None)
            extensions = (
                "basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\n"
                f"extendedKeyUsage={usage}\nsubjectAltName={','.join(names)}\n"
            )
        ext.write_text(extensions, encoding="ascii")
        command(
            "req",
            "-new",
            *(("-newkey", "rsa:2048") if rsa else key_options(classical)),
            "-noenc",
            "-subj",
            f"/CN={name}",
            "-out",
            csr,
            "-keyout",
            key,
        )
        validity = (
            ("-not_before", "20200101000000Z", "-not_after", "20200102000000Z")
            if expired
            else ("-days", "1")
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
            *validity,
            "-extfile",
            ext,
            "-out",
            cert,
        )
        return cert, key

    return transport, authority, issue


@pytest.fixture(scope="module")
def wire_pki_factory(native_wire_pki_factory):
    if not hasattr(ssl.SSLContext, "set_groups"):
        pytest.skip("the OpenSSL peer fixture requires Python 3.15 TLS group controls")
    return native_wire_pki_factory


@pytest.fixture(scope="module")
def wire_pki(wire_pki_factory):
    transport, authority, issue_leaf = wire_pki_factory
    root, partner = authority("test-root"), authority("partner-root")

    def issue(name, uri, usage, serial, issuer=root, **options):
        return issue_leaf(name, uri, usage, serial, issuer, **options)

    return transport, root, partner, issue


@pytest.fixture(scope="module")
def tls_fixture(wire_pki):
    transport, local, partner, issue = wire_pki
    return (
        transport,
        local[0],
        issue("sender", _CLIENT_URI, "clientAuth", "1"),
        issue("receiver", _SERVER_URI, "serverAuth", "2"),
        partner[0],
        issue("partner", _PARTNER_URI, "clientAuth", "3", partner),
        issue("wrong-issuer", _CLIENT_URI, "clientAuth", "4", partner),
    )


@pytest.fixture(scope="module")
def expired_tls_credentials(wire_pki):
    _, _, _, issue = wire_pki
    return (
        issue("expired-client", _CLIENT_URI, "clientAuth", "81", expired=True),
        issue("expired-server", _SERVER_URI, "serverAuth", "82", expired=True),
    )


@pytest.fixture(scope="module")
def certificate_policy_cases(wire_pki, tmp_path_factory):
    _, root, partner, issue = wire_pki
    directory = tmp_path_factory.mktemp("certificate-policy")
    credentials = {}

    def build(role, case):
        key = (role, case)
        if key in credentials:
            return credentials[key]
        uri = _CLIENT_URI if role == "client" else _SERVER_URI
        name = f"{case}-{role}"
        serial = 100 + len(credentials) * 3
        issuer = partner if case == "different_issuer" else root
        intermediates = []
        if case in {"pqc_intermediate", "classical_intermediate"}:
            issuer = issue(
                f"{name}-issuer", None, None, str(serial + 1),
                classical=case == "classical_intermediate", ca=True,
            )
            intermediates.append(issuer[0])
        if case == "extra_classical_cert":
            unrelated = issue(
                f"{name}-unrelated", None, None, str(serial + 2), classical=True, ca=True
            )
            intermediates.append(unrelated[0])
        cert, private_key = issue(
            name,
            None if case == "dns_only" else uri,
            f"{role}Auth",
            str(serial),
            issuer,
            classical=case == "classical_leaf",
            rsa=case == "rsa_leaf",
            extra_uri=uri + "/other" if case == "ambiguous_uri" else None,
        )
        if intermediates:
            chain = directory / f"{name}-chain.pem"
            chain.write_bytes(cert.read_bytes() + b"".join(item.read_bytes() for item in intermediates))
            cert = chain
        credentials[key] = cert, private_key
        return credentials[key]

    return build


@pytest.mark.parametrize(
    "case",
    [
        "hybrid", "hybrid_aes128", "classical_only", "tls_1_2", "wrong_uri",
        "no_client_auth", "expired_server", "redirect", "hybrid_signed_inventory",
        "route_check_unsupported",
    ] + list(_CHAIN_CASES),
)
def test_sdk_and_native_transport_at_receiving_sink(tls_fixture, case, request):
    transport, root, local, remote, *_ = tls_fixture
    if case == "hybrid_signed_inventory":
        mldsa = pytest.importorskip("cryptography.hazmat.primitives.asymmetric.mldsa")
        ed25519 = pytest.importorskip("cryptography.hazmat.primitives.asymmetric.ed25519")
        from nexus_sdk.pq_evidence import sign_transport_inventory, verify_transport_inventory

    if case == "expired_server":
        _, remote = request.getfixturevalue("expired_tls_credentials")
    elif case in _CHAIN_CASES:
        remote = request.getfixturevalue("certificate_policy_cases")("server", case)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = context.maximum_version = (
        ssl.TLSVersion.TLSv1_2 if case == "tls_1_2" else ssl.TLSVersion.TLSv1_3
    )
    context.set_groups("X25519" if case in {"classical_only", "tls_1_2"} else "X25519MLKEM768")
    if case == "hybrid_aes128":
        context.set_ciphersuites("TLS_AES_128_GCM_SHA256")
    context.set_client_sigalgs("mldsa65")
    context.set_server_sigalgs("mldsa65")
    context.set_alpn_protocols(["http/1.1"])
    context.num_tickets = 0
    context.load_cert_chain(*remote)
    context.load_verify_locations(cafile=root)
    context.verify_mode = ssl.CERT_NONE if case == "no_client_auth" else ssl.CERT_REQUIRED
    attempted = []

    def accept_one(listener, redirect_target):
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
                if case == "route_check_unsupported":
                    tls.sendall(b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                    return json.loads(payload)
                if case == "redirect":
                    tls.sendall(
                        b"HTTP/1.1 307 Temporary Redirect\r\nConnection: close\r\n"
                        + f"Location: {redirect_target}\r\nContent-Length: 0\r\n\r\n".encode("ascii")
                    )
                    return json.loads(payload)
                response = b'{"message":{"messageId":"wire-reply"}}'
                tls.sendall(
                    b"HTTP/1.1 200 OK\r\nContent-Type: application/a2a+json\r\nConnection: close\r\n"
                    + f"Content-Length: {len(response)}\r\n\r\n".encode("ascii")
                    + response
                )
                return (
                    line, headers, json.loads(payload), tls.group(), tls.cipher()[0],
                    tls.getpeercert(True),
                )

    envelope = {
        "sender": {"agent_did": "did:nexus:sender"},
        "recipient": {"agent_did": "did:nexus:receiver"},
        "message_id": "wire-test",
        "content": {"goal": "Synthetic test payload"},
    }
    with socket.socket() as listener, socket.socket() as redirect, ThreadPoolExecutor(max_workers=1) as pool:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(10)
        port = listener.getsockname()[1]
        redirect.bind(("127.0.0.1", 0))
        redirect.listen(1)
        redirect_target = f"https://127.0.0.1:{redirect.getsockname()[1]}/message:send"
        sink = pool.submit(accept_one, listener, redirect_target)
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
        if case == "route_check_unsupported":
            with pytest.raises(ProtectedChannelError) as error:
                asyncio.run(channel.check_route(
                    "receiver",
                    sender_did="did:nexus:sender", recipient_did="did:nexus:receiver",
                ))
            assert error.value.code == "admission_recovery_unsupported"
            assert set(sink.result(timeout=6)) == {
                "profile", "messageId", "nexusSenderDID", "nexusRecipientDID"
            }
            assert attempted == [b"POST /nexus/message-admission:check HTTP/1.1\r\n"]
            return
        task = channel.send_task_with_evidence(envelope, "receiver")
        if case == "redirect":
            with pytest.raises(ProtectedChannelError) as error:
                asyncio.run(task)
            assert error.value.code == "response_rejected"
            assert sink.result(timeout=6)["message"]["messageId"] == "wire-test"
            assert len(attempted) == 1
            assert not select.select([redirect], [], [], 0)[0]
            return
        if not case.startswith("hybrid") and case != "pqc_intermediate":
            with pytest.raises(ProtectedChannelError) as error:
                asyncio.run(task)
            assert error.value.code == "handshake_rejected"
            assert sink.result(timeout=6) is None and not attempted
            return
        result = asyncio.run(task)
        line, headers, payload, group, cipher, client = sink.result(timeout=6)
        assert result.response["message"]["messageId"] == "wire-reply"
        evidence = result.transport_evidence
        assert evidence.direction == "outbound"
        assert evidence.cipher_suite == cipher
        assert evidence.key_exchange_group.casefold() == group.casefold()
        if case == "hybrid_signed_inventory":
            pq_signer = mldsa.MLDSA65PrivateKey.generate()
            classical_signer = ed25519.Ed25519PrivateKey.generate()
            record = sign_transport_inventory(
                evidence, scope="wire-observation", mldsa65=pq_signer, ed25519=classical_signer
            )
            assert record.artifact == evidence.to_cyclonedx_bytes()
            verify_transport_inventory(
                record.artifact, record.jws, expected_scope="wire-observation",
                mldsa65=pq_signer.public_key(), ed25519=classical_signer.public_key(),
            )
        if case == "hybrid_aes128":
            assert cipher == "TLS_AES_128_GCM_SHA256"
            inventory = AgBOMManager("did:nexus:sender")
            component = AgBOMComponent("nexus-pq-transport", AgBOMComponentType.LIBRARY)
            inventory.add_component(component)
            artifact = evidence.to_cyclonedx_bytes()
            reference = CryptoInventoryReference.from_artifact(
                f"urn:uuid:{uuid4()}", artifact
            )
            version = inventory.link_crypto_inventory(component.bom_ref, reference)
            (stored,) = version.components[0].crypto_inventory
            assert stored.matches(artifact)
            assert b"TLS_AES_128_GCM_SHA256" in artifact
            assert inventory.verify_chain_integrity() == (True, [])
        assert line.strip() == b"POST /message:send HTTP/1.1"
        assert headers[b"a2a-version"] == b"1.0"
        assert payload["message"]["role"] == "ROLE_USER"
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


@pytest.mark.parametrize("role", ["client", "server"])
@pytest.mark.parametrize("case", ["classical_intermediate", "extra_classical_cert", "rsa_leaf"])
def test_native_rejects_out_of_profile_local_credentials_before_network_use(
    tls_fixture, certificate_policy_cases, tmp_path, role, case
):
    transport, root, *_ = tls_fixture
    cert, key = certificate_policy_cases(role, case)
    if role == "server":
        config, enrollment = tmp_path / "receiver.json", tmp_path / "enrollment.json"
        write_enrollment(enrollment, 1, [enroll("did:nexus:sender", _CLIENT_URI, root)])
        config.write_text(json.dumps({
            "profile": "nexus-a2a-pq/1",
            "listen": "127.0.0.1:0",
            "local_did": "did:nexus:receiver",
            "local_uri": _SERVER_URI,
            "certificate_chain": str(cert),
            "private_key": str(key),
            "enrollment_file": str(enrollment),
            "state_db": str(tmp_path / "receiver.sqlite3"),
            "handler": {"executable": sys.executable},
        }), encoding="utf-8")
        initialize_receiver_state(transport, config)
        with subprocess.Popen(
            [transport, "serve", config], stdout=subprocess.PIPE, stderr=subprocess.PIPE
        ) as process:
            with ThreadPoolExecutor(max_workers=1) as pool:
                try:
                    listening = pool.submit(process.stdout.readline).result(timeout=5)
                finally:
                    if process.poll() is None:
                        process.kill()
                _, errors = process.communicate(timeout=5)
        assert not listening
        assert b"invalid_configuration" in errors
        return

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        peer = EnrolledAgentPeer(
            "did:nexus:receiver", _SERVER_URI,
            f"https://127.0.0.1:{listener.getsockname()[1]}/message:send", root,
        )
        channel = PostQuantumAgentChannel(
            transport, WorkloadCredentials("did:nexus:sender", _CLIENT_URI, cert, key),
            {"receiver": peer}, timeout=2,
        )
        with pytest.raises(ProtectedChannelError) as error:
            asyncio.run(channel.send_task({
                "sender": {"agent_did": "did:nexus:sender"},
                "recipient": {"agent_did": "did:nexus:receiver"},
                "message_id": "local-chain-must-stay-local",
                "content": {"goal": "Synthetic request"},
            }, "receiver"))
        assert error.value.code == "invalid_configuration"
        assert not select.select([listener], [], [], 0)[0]


@pytest.mark.parametrize(
    "case",
    [
        "two_enrolled_domains",
        "independent_peer",
        "wrong_issuer",
        "wrong_sender",
        "wrong_recipient",
        "no_client_cert",
        "expired_client",
        "classical_only",
        "tls_1_2",
    ] + list(_CHAIN_CASES),
)
def test_native_receiver_dispatches_only_authenticated_enrollments(
    tls_fixture, tmp_path, case, request
):
    transport, root, sender, receiver, partner_root, partner, wrong_issuer = tls_fixture
    if case == "expired_client":
        sender, _ = request.getfixturevalue("expired_tls_credentials")
    elif case in _CHAIN_CASES:
        sender = request.getfixturevalue("certificate_policy_cases")("client", case)
    sink = tmp_path / "calls"
    handler = tmp_path / "handler.py"
    handler.write_text(
        "import json, sys\n"
        "from pathlib import Path\n"
        "from uuid import uuid4\n"
        "from nexus_sdk.pq_channel import run_protected_handler\n"
        "def handle(envelope):\n"
        "    sink = Path(sys.argv[1])\n"
        "    sink.mkdir(exist_ok=True)\n"
        "    with (sink / uuid4().hex).open('x', encoding='utf-8') as call:\n"
        "        evidence = envelope.transport_evidence\n"
        "        observed = ([evidence.direction, evidence.key_exchange_group,\n"
        "                     evidence.cipher_suite] if evidence else None)\n"
        "        json.dump([envelope.sender_did, envelope.workload_uri, envelope.message_id, observed], call)\n"
        "    return {'message': {'messageId': envelope.message_id + '-reply'}}\n"
        "run_protected_handler(handle)\n",
        encoding="utf-8",
    )
    config = tmp_path / "receiver.json"
    enrollment = tmp_path / "enrollment.json"
    write_enrollment(
        enrollment,
        1,
        [
            enroll("did:nexus:sender", _CLIENT_URI, root),
            enroll("did:nexus:partner", _PARTNER_URI, partner_root),
        ],
    )
    config.write_text(
        json.dumps(
            {
                "profile": "nexus-a2a-pq/1",
                "listen": "127.0.0.1:0",
                "local_did": "did:nexus:receiver",
                "local_uri": _SERVER_URI,
                "certificate_chain": str(receiver[0]),
                "private_key": str(receiver[1]),
                "enrollment_file": str(enrollment),
                "state_db": str(tmp_path / "receiver.sqlite3"),
                "handler": {
                    "executable": sys.executable,
                    "args": [str(handler), str(sink)],
                    "include_transport_evidence": case in {"independent_peer", "pqc_intermediate"},
                },
            }
        ),
        encoding="utf-8",
    )
    initialize_receiver_state(transport, config)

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
                assert sorted(json.loads(call.read_bytes()) for call in sink.iterdir()) == [
                    ["did:nexus:partner", _PARTNER_URI, "partner", None],
                    ["did:nexus:sender", _CLIENT_URI, "local", None],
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
                            "transport_evidence": {"cipher_suite": "decoy-from-the-peer"},
                        },
                    }
                }
            ).encode()

            def exchange_request():
                with socket.create_connection((host, int(port)), timeout=5) as raw:
                    with context.wrap_socket(raw, server_hostname=host) as connection:
                        connection.sendall(
                            b"POST /message:send HTTP/1.1\r\nHost: localhost\r\n"
                            b"A2A-Version: 1.0\r\nContent-Type: application/a2a+json\r\n"
                            + f"Content-Length: {len(body)}\r\n\r\n".encode()
                            + body
                        )
                        with connection.makefile("rb") as response:
                            return response.read(), connection.group(), connection.cipher()[0]

            if case in {"independent_peer", "pqc_intermediate"}:
                response, group, cipher = exchange_request()
                status_and_headers, reply = response.split(b"\r\n\r\n", 1)
                assert status_and_headers.startswith(b"HTTP/1.1 200 ")
                assert json.loads(reply)["message"]["messageId"] == "independent-reply"
                assert [json.loads(call.read_bytes()) for call in sink.iterdir()] == [
                    [
                        "did:nexus:sender", _CLIENT_URI, "independent",
                        ["inbound", "X25519MLKEM768", cipher],
                    ]
                ]
                assert group.casefold() == "x25519mlkem768"
                return
            if case in {"wrong_sender", "wrong_recipient"}:
                status_and_headers, reply = exchange_request()[0].split(b"\r\n\r\n", 1)
                assert status_and_headers.startswith(b"HTTP/1.1 403 ")
                assert json.loads(reply)["code"] == "enrollment_mismatch"
            else:
                try:
                    reply = exchange_request()[0]
                except (ssl.SSLError, ConnectionError):
                    reply = b""
                assert not reply
            assert not sink.exists()
        finally:
            server.terminate()
            server.communicate(timeout=5)


@pytest.mark.parametrize("readmit", [False, True])
def test_native_receiver_applies_enrollment_cutoff_at_dispatch_and_release(
    tls_fixture, tmp_path, readmit
):
    transport, root, sender, receiver, partner_root, partner, _ = tls_fixture
    enrollment, config = tmp_path / "enrollment.json", tmp_path / "receiver.json"
    handler, sink, release = tmp_path / "handler.py", tmp_path / "calls.jsonl", tmp_path / "release"
    sender_record = enroll("did:nexus:sender", _CLIENT_URI, root)
    partner_record = enroll("did:nexus:partner", _PARTNER_URI, partner_root)
    write_enrollment(enrollment, 1, [sender_record, partner_record])
    original = enrollment.read_bytes()
    handler.write_text(
        "import json, sys, time\n"
        "from pathlib import Path\n"
        "from nexus_sdk.pq_channel import run_protected_handler\n"
        "def handle(envelope):\n"
        "    with Path(sys.argv[1]).open('a', encoding='utf-8') as calls:\n"
        "        print(json.dumps([envelope.message_id, envelope.enrollment_revision]), file=calls)\n"
        "    if envelope.message_id == 'held':\n"
        "        deadline = time.monotonic() + 7\n"
        "        while not Path(sys.argv[2]).exists() and time.monotonic() < deadline:\n"
        "            time.sleep(0.02)\n"
        "    return {'message': {'messageId': envelope.message_id + '-reply'}}\n"
        "run_protected_handler(handle)\n",
        encoding="utf-8",
    )
    config.write_text(
        json.dumps(
            {
                "profile": "nexus-a2a-pq/1",
                "listen": "127.0.0.1:0",
                "local_did": "did:nexus:receiver",
                "local_uri": _SERVER_URI,
                "certificate_chain": str(receiver[0]),
                "private_key": str(receiver[1]),
                "enrollment_file": str(enrollment),
                "state_db": str(tmp_path / "receiver.sqlite3"),
                "handler": {
                    "executable": sys.executable,
                    "args": [str(handler), str(sink), str(release)],
                },
            }
        ),
        encoding="utf-8",
    )
    initialize_receiver_state(transport, config)

    def context_for(creds):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_3
        context.set_groups("X25519MLKEM768")
        context.set_alpn_protocols(["http/1.1"])
        context.load_verify_locations(cafile=root)
        context.load_cert_chain(*creds)
        return context

    def request_bytes(identity, message_id):
        body = json.dumps(
            {
                "message": {
                    "role": "ROLE_AGENT",
                    "messageId": message_id,
                    "parts": [{"text": "Synthetic request"}],
                    "metadata": {
                        "nexusSenderDID": identity,
                        "nexusRecipientDID": "did:nexus:receiver",
                    },
                }
            }
        ).encode()
        headers = (
            b"POST /message:send HTTP/1.1\r\nHost: localhost\r\n"
            b"A2A-Version: 1.0\r\nContent-Type: application/a2a+json\r\n"
            + f"Content-Length: {len(body)}\r\n".encode()
        )
        return headers, body

    def send(connection, identity, message_id):
        headers, body = request_bytes(identity, message_id)
        connection.sendall(headers + b"\r\n" + body)
        return read_reply(connection)

    def read_reply(connection):
        with HTTPResponse(connection) as response:
            response.begin()
            return response.status, response.read()

    with (
        subprocess.Popen(
            [transport, "serve", config],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        ) as server,
        ThreadPoolExecutor(max_workers=2) as pool,
    ):
        try:
            line = pool.submit(server.stdout.readline).result(timeout=8)
            assert line, "receiver did not accept its enrollment configuration"
            readiness = json.loads(line)
            assert readiness["status"] == "listening"
            host, port = readiness["address"].split(":")

            def expect_applied(revision):
                record = json.loads(pool.submit(server.stderr.readline).result(timeout=4))
                assert record["status"] == "enrollment_applied"
                assert record["revision"] == revision
                assert record["applied_at_unix"] < record["valid_until_unix"]

            def connect(context):
                raw = socket.create_connection((host, int(port)), timeout=5)
                return context.wrap_socket(raw, server_hostname=host)

            def request(context, identity, message_id):
                with connect(context) as connection:
                    return send(connection, identity, message_id)

            def denied_connection(context, identity, message_id):
                try:
                    return request(context, identity, message_id)
                except (ssl.SSLError, ConnectionError):
                    return None

            def start_sdk_task():
                channel = PostQuantumAgentChannel(
                    transport,
                    WorkloadCredentials("did:nexus:sender", _CLIENT_URI, *sender),
                    {
                        "receiver": EnrolledAgentPeer(
                            "did:nexus:receiver",
                            _SERVER_URI,
                            f"https://{host}:{port}/message:send",
                            root,
                        )
                    },
                    timeout=8,
                )
                return asyncio.run(
                    channel.send_task(
                        {
                            "sender": {"agent_did": "did:nexus:sender"},
                            "recipient": {"agent_did": "did:nexus:receiver"},
                            "message_id": "held",
                            "content": {"goal": "Synthetic request"},
                        },
                        "receiver",
                    )
                )

            expect_applied(1)
            sender_context, partner_context = context_for(sender), context_for(partner)
            with connect(sender_context) as idle:
                headers, body = request_bytes("did:nexus:sender", "late")
                idle.sendall(headers + b"Expect: 100-continue\r\n\r\n")
                with idle.makefile("rb") as response:
                    assert response.readline().startswith(b"HTTP/1.1 100 ")
                    assert response.readline() == b"\r\n"
                pending = pool.submit(start_sdk_task)
                deadline = time.monotonic() + 4
                while (
                    not sink.exists() or not sink.stat().st_size
                ) and time.monotonic() < deadline:
                    time.sleep(0.02)
                assert json.loads(sink.read_text().splitlines()[0]) == ["held", 1]

                write_enrollment(enrollment, 2, [partner_record])
                expect_applied(2)
                if not readmit:
                    idle.sendall(body)
                    status, reply = read_reply(idle)
                    assert status == 403 and json.loads(reply)["code"] == "enrollment_changed"
                assert request(partner_context, "did:nexus:partner", "partner") == (
                    200,
                    b'{"message":{"messageId":"partner-reply"}}',
                )
                assert not denied_connection(sender_context, "did:nexus:sender", "reconnect")
                expected_calls = [["held", 1], ["partner", 2]]
                current_revision = 2
                if readmit:
                    current_revision = 3
                    write_enrollment(enrollment, current_revision, [sender_record, partner_record])
                    expect_applied(3)
                    assert request(sender_context, "did:nexus:sender", "readmitted") == (
                        200,
                        b'{"message":{"messageId":"readmitted-reply"}}',
                    )
                    expected_calls.append(["readmitted", 3])
                    idle.sendall(body)
                    status, reply = read_reply(idle)
                    assert status == 403 and json.loads(reply)["code"] == "enrollment_changed"
                release.touch()
                with pytest.raises(ProtectedChannelError) as refusal:
                    pending.result(timeout=6)
                assert refusal.value.code == "enrollment_changed"

            write_enrollment(enrollment, current_revision, [sender_record])
            assert not denied_connection(sender_context, "did:nexus:sender", "same-revision-change")
            staged = enrollment.with_suffix(".restoring")
            staged.write_bytes(original)
            staged.replace(enrollment)
            assert not denied_connection(partner_context, "did:nexus:partner", "rollback")
            write_enrollment(
                enrollment, current_revision + 1, [partner_record], valid_until=int(time.time()) - 1
            )
            assert not denied_connection(partner_context, "did:nexus:partner", "expired")
            enrollment.unlink()
            assert not denied_connection(partner_context, "did:nexus:partner", "missing")
            write_enrollment(enrollment, current_revision + 2, [partner_record])
            assert request(partner_context, "did:nexus:partner", "restored") == (
                200,
                b'{"message":{"messageId":"restored-reply"}}',
            )
            expected_calls.append(["restored", current_revision + 2])
            expect_applied(current_revision + 2)
            if not readmit:
                expiry = int(time.time()) + 3
                write_enrollment(
                    enrollment, current_revision + 3, [partner_record], valid_until=expiry
                )
                expect_applied(current_revision + 3)
                time.sleep(max(0, expiry - time.time()) + 0.05)
                assert not denied_connection(partner_context, "did:nexus:partner", "lease-ended")
            assert [json.loads(line) for line in sink.read_text().splitlines()] == expected_calls
        finally:
            release.touch()
            server.terminate()
            server.communicate(timeout=5)


@contextmanager
def running_receiver(transport, config, *, observe=None, audit=None):
    with (
        subprocess.Popen(
            [transport, "serve", config],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=audit if audit is not None else subprocess.PIPE,
        ) as server,
        ThreadPoolExecutor(max_workers=1) as pool,
    ):
        try:
            line = pool.submit(server.stdout.readline).result(timeout=8)
            if not line:
                error = (
                    Path(audit.name).read_bytes() if audit is not None else server.stderr.read()
                )
                pytest.fail(f"receiver did not start: {error.decode()}")
            readiness = json.loads(line)
            assert readiness["status"] == "listening"
            if observe is not None:
                observe(server.pid, readiness)
            yield readiness["address"]
        finally:
            server.kill()
            server.communicate(timeout=5)


def test_native_transport_with_installed_runtime(native_wire_pki_factory, tmp_path):
    """Exercise both SDK endpoints without using Python's own TLS group controls."""
    transport, authority, issue = native_wire_pki_factory
    alpha, beta = authority("compatibility-sender-root"), authority("compatibility-receiver-root")
    sender = issue("compatibility-sender", _CLIENT_URI, "clientAuth", "301", alpha)
    receiver = issue("compatibility-receiver", _SERVER_URI, "serverAuth", "302", beta)
    sender_did, receiver_did = "did:nexus:compatibility-sender", "did:nexus:compatibility-receiver"
    handler = Path(__file__).resolve().parents[3] / "transport/qualification/transport_probe.py"
    ledger = tmp_path / "ledger"
    ledger.mkdir()

    def pin(certificate):
        raw = ssl.PEM_cert_to_DER_cert(certificate.read_text(encoding="ascii"))
        return hashlib.sha384(raw).hexdigest()

    def configure(did, uri, credentials, name, **options):
        path = tmp_path / f"{name}.json"
        path.write_text(
            json.dumps({
                "profile": "nexus-a2a-pq/1",
                "local_did": did,
                "local_uri": uri,
                "certificate_chain": str(credentials[0]),
                "private_key": str(credentials[1]),
                "state_db": str(tmp_path / f"{name}.sqlite3"),
                "require_leaf_pins": True,
                **options,
            }),
            encoding="utf-8",
        )
        return path

    enrollment = tmp_path / "receiver-enrollment.json"
    write_enrollment(enrollment, 1, [
        {**enroll(sender_did, _CLIENT_URI, alpha[0]), "leaf_sha384": [pin(sender[0])]},
    ])
    receiver_config = configure(
        receiver_did, _SERVER_URI, receiver, "receiver",
        listen="127.0.0.1:0",
        enrollment_file=str(enrollment),
        handler={
            "executable": sys.executable,
            "args": [str(handler), "receive", "--ledger", str(ledger)],
            "include_transport_evidence": True,
        },
    )
    initialize_receiver_state(transport, receiver_config)
    sender_config = configure(sender_did, _CLIENT_URI, sender, "sender")
    subprocess.run(
        [transport, "init-sender", sender_config], check=True, capture_output=True, timeout=6
    )

    with running_receiver(transport, receiver_config) as address:
        publication = tmp_path / "sender-enrollment.json"
        write_enrollment(publication, 1, [{
            "name": "receiver",
            **enroll(receiver_did, _SERVER_URI, beta[0]),
            "endpoint": f"https://{address}/message:send",
            "leaf_sha384": [pin(receiver[0])],
        }])
        subprocess.run(
            [transport, "publish-sender", sender_config, publication],
            check=True, capture_output=True, timeout=6,
        )
        channel = PostQuantumAgentChannel(transport, sender_config=sender_config, timeout=8)

        async def check():
            return await channel.check_route(
                "receiver", sender_did=sender_did, recipient_did=receiver_did
            )

        route = asyncio.run(check())
        assert route.enrollment_revision == 1
        assert route.transport_evidence.key_exchange_group == "X25519MLKEM768"
        assert not list(ledger.iterdir())
        probe = {
            "sender": {"agent_did": sender_did},
            "recipient": {"agent_did": receiver_did},
            "message_id": str(uuid4()),
            "content": {"goal": "NEXUS transport qualification"},
        }
        delivery = asyncio.run(channel.send_task_with_evidence(probe, "receiver"))
        assert delivery.response["message"]["metadata"]["nexusQualificationMessageId"] == (
            probe["message_id"]
        )
        with pytest.raises(ProtectedChannelError) as duplicate:
            asyncio.run(channel.send_task(probe, "receiver"))
        assert duplicate.value.code == "message_already_admitted"
        write_enrollment(enrollment, 2, [])
        with pytest.raises(ProtectedChannelError) as revoked:
            asyncio.run(check())
        assert revoked.value.code in {"handshake_rejected", "response_rejected"}

    (record_file,) = ledger.iterdir()
    record = json.loads(record_file.read_bytes())
    assert (record["message_id"], record["sender_did"], record["recipient_did"]) == (
        probe["message_id"], sender_did, receiver_did,
    )
    assert record["transport"]["direction"] == "inbound"
    assert record["transport"]["cipher_suite"] == delivery.transport_evidence.cipher_suite


def test_native_receiver_durable_state(tls_fixture, tmp_path):
    transport, root, sender, receiver, partner_root, partner, _ = tls_fixture
    config, enrollment = tmp_path / "receiver.json", tmp_path / "enrollment.json"
    handler, sink = tmp_path / "handler.py", tmp_path / "calls.jsonl"
    state_db, sender_root = tmp_path / "receiver.sqlite3", tmp_path / "sender-root.pem"
    sender_root.write_bytes(root.read_bytes())
    sender_did, partner_did = "did:nexus:sender", "did:nexus:partner"
    sender_record = enroll(sender_did, _CLIENT_URI, sender_root)
    partner_record = enroll(partner_did, _PARTNER_URI, partner_root)
    write_enrollment(enrollment, 1, [sender_record, partner_record])
    original = enrollment.read_bytes()
    handler.write_text(
        "import json, sys\n"
        "from pathlib import Path\n"
        "from nexus_sdk.pq_channel import run_protected_handler\n"
        "def handle(envelope):\n"
        "    with Path(sys.argv[1]).open('a', encoding='utf-8') as calls:\n"
        "        print(json.dumps([envelope.sender_did, envelope.message_id]), file=calls)\n"
        "    if envelope.message_id == 'fails':\n"
        "        raise RuntimeError('simulated failure after the handler received the request')\n"
        "    return {'message': {'messageId': envelope.message_id + '-reply'}}\n"
        "run_protected_handler(handle)\n",
        encoding="utf-8",
    )
    settings = {
        "profile": "nexus-a2a-pq/1",
        "listen": "127.0.0.1:0",
        "local_did": "did:nexus:receiver",
        "local_uri": _SERVER_URI,
        "certificate_chain": str(receiver[0]),
        "private_key": str(receiver[1]),
        "enrollment_file": str(enrollment),
        "state_db": str(state_db),
        "replay_capacity": 3,
        "handler": {"executable": sys.executable, "args": [str(handler), str(sink)]},
    }
    config.write_text(json.dumps(settings), encoding="utf-8")

    def fails_to_start(mode, code):
        result = subprocess.run([transport, mode, config], capture_output=True, timeout=8)
        assert result.returncode != 0
        assert not result.stdout
        assert code.encode() in result.stderr

    async def send(address, did, uri, credentials, message_id, goal="Synthetic request"):
        peer = EnrolledAgentPeer(
            settings["local_did"], _SERVER_URI, f"https://{address}/message:send", root
        )
        channel = PostQuantumAgentChannel(
            transport, WorkloadCredentials(did, uri, *credentials), {"receiver": peer}, timeout=8
        )
        return await channel.send_task(
            {
                "sender": {"agent_did": did},
                "recipient": {"agent_did": settings["local_did"]},
                "message_id": message_id,
                "content": {"goal": goal},
            },
            "receiver",
        )

    async def race(first, second):
        return await asyncio.gather(
            send(first, sender_did, _CLIENT_URI, sender, "once"),
            send(second, sender_did, _CLIENT_URI, sender, "once", "Changed content"),
            return_exceptions=True,
        )

    fails_to_start("serve", "receiver_state_unavailable")
    assert not state_db.exists()
    initialize_receiver_state(transport, config)
    fails_to_start("init-state", "receiver_state_initialization_failed")

    with (
        running_receiver(transport, config) as first,
        running_receiver(transport, config) as second,
    ):
        results = asyncio.run(race(first, second))
        assert [item for item in results if isinstance(item, dict)] == [
            {"message": {"messageId": "once-reply"}}
        ]
        refusals = [item for item in results if isinstance(item, ProtectedChannelError)]
        assert [item.code for item in refusals] == ["message_already_admitted"]
        assert asyncio.run(send(first, partner_did, _PARTNER_URI, partner, "once")) == {
            "message": {"messageId": "once-reply"}
        }
        with pytest.raises(ProtectedChannelError) as failure:
            asyncio.run(send(first, sender_did, _CLIENT_URI, sender, "fails"))
        assert failure.value.code == "handler_failed"

    write_enrollment(enrollment, 2, [sender_record])
    current = enrollment.read_bytes()
    with running_receiver(transport, config) as restarted:
        for message_id in ("once", "fails"):
            with pytest.raises(ProtectedChannelError) as refusal:
                asyncio.run(send(restarted, sender_did, _CLIENT_URI, sender, message_id))
            assert refusal.value.code == "message_already_admitted"
        with pytest.raises(ProtectedChannelError) as refusal:
            asyncio.run(send(restarted, sender_did, _CLIENT_URI, sender, "new"))
        assert refusal.value.code == "replay_capacity_exhausted"

    enrollment.write_bytes(original)
    fails_to_start("serve", "enrollment_unavailable")
    enrollment.write_bytes(current)
    sender_root.write_bytes(partner_root.read_bytes())
    fails_to_start("serve", "enrollment_unavailable")
    sender_root.write_bytes(root.read_bytes())
    config.write_text(
        json.dumps({**settings, "local_did": "did:nexus:different"}), encoding="utf-8"
    )
    fails_to_start("serve", "receiver_state_unavailable")
    config.write_text(json.dumps(settings), encoding="utf-8")
    with running_receiver(transport, config) as restarted:
        with pytest.raises(ProtectedChannelError) as refusal:
            asyncio.run(send(restarted, sender_did, _CLIENT_URI, sender, "once"))
        assert refusal.value.code == "message_already_admitted"

    standby_db = tmp_path / "standby.sqlite3"
    with closing(sqlite3.connect(state_db)) as primary, closing(sqlite3.connect(standby_db)) as standby:
        primary.backup(standby)
        assert standby.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    config.write_text(
        json.dumps({
            **settings, "state_db": str(standby_db), "replay_capacity": 4, "sender_replay_capacity": 3,
        }),
        encoding="utf-8",
    )
    enrollment.write_bytes(original)
    fails_to_start("serve", "enrollment_unavailable")
    enrollment.write_bytes(current)
    with running_receiver(transport, config) as standby_address:
        with pytest.raises(ProtectedChannelError) as refusal:
            asyncio.run(send(standby_address, sender_did, _CLIENT_URI, sender, "once"))
        assert refusal.value.code == "message_already_admitted"
        assert asyncio.run(send(standby_address, sender_did, _CLIENT_URI, sender, "after-handoff")) == {
            "message": {"messageId": "after-handoff-reply"}
        }

    assert [json.loads(line) for line in sink.read_text().splitlines()] == [
        [sender_did, "once"],
        [partner_did, "once"],
        [sender_did, "fails"],
        [sender_did, "after-handoff"],
    ]


def test_protected_batches_across_two_trust_domains(wire_pki, tmp_path):
    transport, alpha_root, beta_root, issue = wire_pki
    names = ("alpha", "alpha-worker", "beta", "beta-worker")
    agents = {}
    for serial, name in enumerate(names, start=10):
        domain = name.split("-")[0]
        issuer = alpha_root if domain == "alpha" else beta_root
        uri = f"spiffe://{domain}.example/agents/{name}"
        cert, key = issue(name, uri, "clientAuth,serverAuth", str(serial), issuer)
        agents[name] = {
            "did": f"did:nexus:{name}",
            "uri": uri,
            "root": str(issuer[0]),
            "cert": str(cert),
            "key": str(key),
        }

    handler = tmp_path / "topology_handler.py"
    handler.write_text(
        """
import asyncio
import json
import sys
import time
from pathlib import Path
from uuid import uuid4

from nexus_sdk.pq_channel import (
    EnrolledAgentPeer, PostQuantumAgentChannel, WorkloadCredentials, run_protected_handler,
)

options = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))

def handle(envelope):
    message = envelope.body["message"]
    goal = message["parts"][0]["text"]
    metadata = message["metadata"]
    record = {
        "sender": envelope.sender_did,
        "recipient": envelope.recipient_did,
        "message_id": envelope.message_id,
        "revision": envelope.enrollment_revision,
        "goal": goal,
        "parent": metadata.get("nexusParentMessageId"),
        "thread": metadata.get("nexusThreadId"),
        "task": metadata.get("nexusTaskId"),
    }
    with (Path(options["sink"]) / uuid4().hex).open("x", encoding="utf-8") as call:
        json.dump(record, call)
    result = {"agent": envelope.recipient_did}
    if goal == "assign-child":
        child = options["child"]
        me = options["local"]
        channel = PostQuantumAgentChannel(
            Path(options["transport"]),
            WorkloadCredentials(me["did"], me["uri"], Path(me["cert"]), Path(me["key"])),
            {"child": EnrolledAgentPeer(
                child["did"], child["uri"], child["endpoint"], Path(child["root"])
            )},
            timeout=4,
        )
        batch = asyncio.run(channel.send_tasks({"child": {
            "sender": {"agent_did": envelope.recipient_did},
            "recipient": {"agent_did": child["did"]},
            "message_id": "child-1",
            "thread_id": record["thread"],
            "task_id": record["task"],
            "parent_message_id": envelope.message_id,
            "content": {"goal": "child-only"},
        }}, collect_evidence=True))
        assert batch["child"].transport_evidence.direction == "outbound"
        result["child"] = batch["child"].status
    if goal == "delay-reply":
        time.sleep(8)
    return {"message": {"messageId": "reply", "role": "ROLE_AGENT", "parts": [{"data": result}]}}

run_protected_handler(handle)
""",
        encoding="utf-8",
    )
    sink = tmp_path / "topology-sink"
    sink.mkdir()

    def publish(receiver, revision, senders):
        write_enrollment(
            tmp_path / f"{receiver}-enrollment.json",
            revision,
            [
                enroll(agents[name]["did"], agents[name]["uri"], Path(agents[name]["root"]))
                for name in senders
            ],
        )

    def boot(stack, name, permitted, *, child=None):
        local = agents[name]
        options = tmp_path / f"{name}-handler.json"
        options.write_text(
            json.dumps(
                {"sink": str(sink), "local": local, "transport": str(transport), "child": child}
            ),
            encoding="utf-8",
        )
        config = tmp_path / f"{name}.json"
        config.write_text(
            json.dumps(
                {
                    "profile": "nexus-a2a-pq/1",
                    "listen": "127.0.0.1:0",
                    "local_did": local["did"],
                    "local_uri": local["uri"],
                    "certificate_chain": local["cert"],
                    "private_key": local["key"],
                    "enrollment_file": str(tmp_path / f"{name}-enrollment.json"),
                    "state_db": str(tmp_path / f"{name}.sqlite3"),
                    "handler": {"executable": sys.executable, "args": [str(handler), str(options)]},
                }
            ),
            encoding="utf-8",
        )
        initialize_receiver_state(transport, config)
        publish(name, 1, permitted)
        address = stack.enter_context(running_receiver(transport, config))
        local["endpoint"] = f"https://{address}/message:send"

    async def batch(source, tasks, *, timeout=8):
        local = agents[source]
        routes, deliveries = {}, {}
        for target, (message_id, goal) in tasks.items():
            if target in agents:
                peer = agents[target]
                routes[target] = EnrolledAgentPeer(
                    peer["did"], peer["uri"], peer["endpoint"], Path(peer["root"])
                )
            deliveries[target] = {
                "sender": {"agent_did": local["did"]},
                "recipient": {"agent_did": f"did:nexus:{target}"},
                "message_id": message_id,
                "thread_id": "thread-1",
                "task_id": "task-1",
                "content": {"goal": goal},
            }
        channel = PostQuantumAgentChannel(
            transport,
            WorkloadCredentials(
                local["did"], local["uri"], Path(local["cert"]), Path(local["key"])
            ),
            routes,
            timeout=timeout,
        )
        return await channel.send_tasks(deliveries, collect_evidence=True)

    async def fan_in():
        return await asyncio.gather(
            batch("beta", {"alpha": ("fanin-b", "reply-from-beta")}),
            batch("beta-worker", {"alpha": ("fanin-worker", "reply-from-worker")}),
        )

    alpha_swarm, beta_swarm = ("alpha", "alpha-worker"), ("beta", "beta-worker")
    opposite = dict.fromkeys(alpha_swarm, beta_swarm) | dict.fromkeys(beta_swarm, alpha_swarm)
    fleet_revision = {name: 3 if name == "beta" else 2 for name in names}

    async def exchange_swarms():
        return await asyncio.gather(
            *(
                batch(
                    source,
                    {
                        target: (f"{source}-to-{target}", f"payload-{source}-to-{target}")
                        for target in targets
                    },
                )
                for source, targets in opposite.items()
            )
        )

    with ExitStack() as stack:
        boot(stack, "beta-worker", ["beta"])
        boot(stack, "alpha-worker", ["alpha"])
        boot(stack, "alpha", ["beta", "beta-worker"])
        boot(stack, "beta", ["alpha"], child=agents["beta-worker"])

        result = asyncio.run(
            batch(
                "alpha",
                {
                    "alpha-worker": ("local-1", "alpha-worker-only"),
                    "beta": ("parent-1", "assign-child"),
                    "unknown": ("withheld", "withheld-payload"),
                },
            )
        )
        assert result["alpha-worker"].status == "reply_received"
        assert result["alpha-worker"].message_id == "local-1"
        assert result["beta"].status == "reply_received"
        assert result["beta"].message_id == "parent-1"
        assert result["beta"].response["message"]["parts"] == [
            {"data": {"agent": "did:nexus:beta", "child": "reply_received"}}
        ]
        for peer in ("alpha-worker", "beta"):
            assert result[peer].transport_evidence.key_exchange_group == "X25519MLKEM768"
        assert (result["unknown"].status, result["unknown"].code) == (
            "not_sent",
            "peer_not_enrolled",
        )
        assert result["unknown"].transport_evidence is None

        for output in asyncio.run(fan_in()):
            assert output["alpha"].status == "reply_received"
            assert output["alpha"].transport_evidence.direction == "outbound"
        replay = asyncio.run(batch("beta", {"alpha": ("fanin-b", "replayed-payload")}))
        assert (replay["alpha"].status, replay["alpha"].code) == (
            "outcome_unknown",
            "message_already_admitted",
        )

        partial = asyncio.run(
            batch(
                "alpha",
                {
                    "alpha-worker": ("delay", "delay-reply"),
                    "beta": ("parallel", "beta-only"),
                },
                timeout=5,
            )
        )
        assert partial["beta"].status == "reply_received"
        assert (partial["alpha-worker"].status, partial["alpha-worker"].code) == (
            "outcome_unknown",
            "transport_timeout",
        )
        assert partial["alpha-worker"].transport_evidence is None

        publish("beta", 2, ["alpha-worker"])
        eligible = asyncio.run(batch("alpha-worker", {"beta": ("new-member", "new-member-only")}))
        assert eligible["beta"].status == "reply_received"
        removed = asyncio.run(batch("alpha", {"beta": ("removed", "removed-member-payload")}))
        assert removed["beta"].status != "reply_received"

        for name, approved in opposite.items():
            publish(name, fleet_revision[name], approved)
        swarm_replies = asyncio.run(exchange_swarms())
        for (source, targets), replies in zip(opposite.items(), swarm_replies, strict=True):
            assert set(replies) == set(targets)
            for target, result in replies.items():
                assert result.status == "reply_received"
                assert result.message_id == f"{source}-to-{target}"
                assert result.transport_evidence.direction == "outbound"
                assert result.response["message"]["parts"] == [
                    {"data": {"agent": f"did:nexus:{target}"}}
                ]

    calls = [json.loads(record.read_bytes()) for record in sink.iterdir()]
    fleet_calls = {
        (
            f"did:nexus:{source}", f"did:nexus:{target}", f"{source}-to-{target}",
            f"payload-{source}-to-{target}", fleet_revision[target],
        )
        for source, targets in opposite.items()
        for target in targets
    }
    assert len(calls) == 8 + len(fleet_calls)
    assert {
        (call["sender"], call["recipient"], call["message_id"], call["goal"], call["revision"])
        for call in calls
    } == {
        ("did:nexus:alpha", "did:nexus:alpha-worker", "local-1", "alpha-worker-only", 1),
        ("did:nexus:alpha", "did:nexus:beta", "parent-1", "assign-child", 1),
        ("did:nexus:beta", "did:nexus:beta-worker", "child-1", "child-only", 1),
        ("did:nexus:beta", "did:nexus:alpha", "fanin-b", "reply-from-beta", 1),
        ("did:nexus:beta-worker", "did:nexus:alpha", "fanin-worker", "reply-from-worker", 1),
        ("did:nexus:alpha", "did:nexus:alpha-worker", "delay", "delay-reply", 1),
        ("did:nexus:alpha", "did:nexus:beta", "parallel", "beta-only", 1),
        ("did:nexus:alpha-worker", "did:nexus:beta", "new-member", "new-member-only", 2),
    } | fleet_calls
    (delegated,) = [call for call in calls if call["message_id"] == "child-1"]
    assert (delegated["parent"], delegated["thread"], delegated["task"]) == (
        "parent-1",
        "thread-1",
        "task-1",
    )


def test_live_sender_cutoff_at_an_independent_peer(wire_pki, tmp_path):
    transport, alpha, beta, issue = wire_pki
    sender = issue("outbound-sender", _CLIENT_URI, "clientAuth", "21", alpha)
    primary = issue("outbound-primary", _SERVER_URI, "serverAuth", "22", alpha)
    unaffected = issue("outbound-unaffected", _PARTNER_URI, "serverAuth", "23", beta)
    settings = tmp_path / "sender.json"
    publication = tmp_path / "senders-enrollment.json"
    settings.write_text(
        json.dumps(
            {
                "profile": "nexus-a2a-pq/1",
                "local_did": "did:nexus:sender",
                "local_uri": _CLIENT_URI,
                "certificate_chain": str(sender[0]),
                "private_key": str(sender[1]),
                "state_db": str(tmp_path / "sender.sqlite3"),
            }
        ),
        encoding="utf-8",
    )
    channel = PostQuantumAgentChannel(transport, sender_config=settings, timeout=12)
    recorded = []

    def cli(command, *arguments, succeeds=True):
        result = subprocess.run(
            [transport, command, settings, *arguments], capture_output=True, timeout=6
        )
        if succeeds:
            assert result.returncode == 0, result.stderr.decode()
            return json.loads(result.stdout) if result.stdout else None
        assert result.returncode != 0 and not result.stdout
        return result.stderr.decode()

    def publish(revision, routes, *, expires=None):
        write_enrollment(publication, revision, routes, valid_until=expires)
        applied = cli("publish-sender", publication)
        assert applied["status"] == "sender_enrollment_applied"
        assert applied["profile"] == "nexus-a2a-pq/1"
        assert applied["publication_sha384"] == hashlib.sha384(publication.read_bytes()).hexdigest()
        with closing(sqlite3.connect(tmp_path / "sender.sqlite3")) as db:
            (fingerprint,) = db.execute("SELECT fingerprint FROM sender WHERE id = 1").fetchone()
        assert applied["enrollment_sha384"] == fingerprint.hex()
        assert applied["sender_did"] == "did:nexus:sender"
        assert applied["sender_workload_uri"] == _CLIENT_URI
        assert applied["revision"] == revision
        assert applied["applied_at_unix"] <= applied["acknowledged_at_unix"]

    def envelope(name, message_id, *, recipient=None):
        return {
            "sender": {"agent_did": "did:nexus:sender"},
            "recipient": {"agent_did": recipient or f"did:nexus:{name}"},
            "message_id": message_id,
            "content": {"goal": f"for-{name}"},
        }

    def send(name, message_id, *, recipient=None):
        return asyncio.run(channel.send_task(envelope(name, message_id, recipient=recipient), name))

    def refuse(code, action, *args, **kwargs):
        with pytest.raises(ProtectedChannelError) as error:
            action(*args, **kwargs)
        assert error.value.code == code

    def listen():
        listener = socket.socket()
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        listener.settimeout(8)
        return listener

    def entry(name, uri, issuer, listener):
        return {
            "name": name,
            "agent_did": f"did:nexus:{name}",
            "workload_uri": uri,
            "endpoint": f"https://127.0.0.1:{listener.getsockname()[1]}/message:send",
            "trust_bundle": str(issuer),
        }

    def stock_peer(
        listener,
        certificate,
        *,
        accepted=None,
        handshake=None,
        received=None,
        reply=None,
        expect_empty=False,
    ):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ctx.maximum_version = ssl.TLSVersion.TLSv1_3
        ctx.set_groups("X25519MLKEM768")
        ctx.set_alpn_protocols(["http/1.1"])
        ctx.load_cert_chain(*certificate)
        ctx.load_verify_locations(cafile=alpha[0])
        ctx.verify_mode = ssl.CERT_REQUIRED
        with listener.accept()[0] as raw:
            raw.settimeout(6)
            if accepted:
                accepted.set()
            if handshake:
                assert handshake.wait(6)
            try:
                connected = ctx.wrap_socket(raw, server_side=True)
            except (ConnectionError, ssl.SSLEOFError):
                if expect_empty:
                    return None
                raise
            with connected as tls:
                assert tls.group().lower() == "x25519mlkem768"
                assert tls.getpeercert(True) == ssl.PEM_cert_to_DER_cert(
                    sender[0].read_text(encoding="ascii")
                )
                if expect_empty:
                    # A withdrawn recipient can complete TLS before seeing the sender close.
                    try:
                        assert not tls.recv(1)
                    except (ConnectionError, ssl.SSLEOFError):
                        pass
                    return None
                with tls.makefile("rb") as request:
                    line = request.readline()
                    assert line == b"POST /message:send HTTP/1.1\r\n"
                    headers = {}
                    while line := request.readline().strip():
                        key, value = line.split(b":", 1)
                        headers[key.lower()] = value.strip()
                    message = json.loads(request.read(int(headers[b"content-length"])))["message"]
                recorded.append(
                    (
                        message["messageId"],
                        message["metadata"]["nexusRecipientDID"],
                        message["parts"][0]["text"],
                    )
                )
                if received:
                    received.set()
                if reply:
                    assert reply.wait(6)
                body = b'{"message":{"messageId":"wire-reply","parts":[{"text":"private reply"}]}}'
                try:
                    tls.sendall(
                        b"HTTP/1.1 200 OK\r\nContent-Type: application/a2a+json\r\n"
                        + f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode()
                        + body
                    )
                except ConnectionError:
                    pass
                return message["messageId"]

    with (
        listen() as primary_port,
        listen() as unaffected_port,
        ThreadPoolExecutor(max_workers=6) as pool,
    ):
        primary_route = entry("primary", _SERVER_URI, alpha[0], primary_port)
        unaffected_route = entry("unaffected", _PARTNER_URI, beta[0], unaffected_port)
        refuse("sender_enrollment_unavailable", send, "primary", "missing-state")
        assert not (tmp_path / "sender.sqlite3").exists()
        cli("init-sender")
        assert "sender_enrollment_unavailable" in cli("init-sender", succeeds=False)
        refuse("sender_enrollment_unavailable", send, "primary", "missing-enrollment")
        publish(1, [primary_route, unaffected_route])
        floor_one = publication.read_bytes()

        refused_tcp, unaffected_tcp, resume_tls = Event(), Event(), Event()
        denied_peer = pool.submit(
            stock_peer,
            primary_port,
            primary,
            accepted=refused_tcp,
            handshake=resume_tls,
            expect_empty=True,
        )
        other_peer = pool.submit(
            stock_peer, unaffected_port, unaffected, accepted=unaffected_tcp, handshake=resume_tls
        )
        denied_client = pool.submit(send, "primary", "stale-generation")
        other_client = pool.submit(send, "unaffected", "unaffected")
        try:
            assert refused_tcp.wait(6) and unaffected_tcp.wait(6)
            publish(2, [unaffected_route])
            refuse("recipient_enrollment_changed", send, "primary", "while-removed")
            publish(3, [primary_route, unaffected_route])
        finally:
            resume_tls.set()

        refuse("recipient_enrollment_changed", denied_client.result, 8)
        assert denied_peer.result(timeout=8) is None
        assert other_client.result(timeout=8)["message"]["messageId"] == "wire-reply"
        assert other_peer.result(timeout=8) == "unaffected"
        refuse("recipient_mismatch", send, "primary", "wrong-did", recipient="did:nexus:other")

        admitted, release_reply = Event(), Event()
        observer = pool.submit(
            stock_peer, primary_port, primary, received=admitted, reply=release_reply
        )
        pending = pool.submit(send, "primary", "before-reply-cutoff")
        try:
            assert admitted.wait(6)
            publish(4, [unaffected_route])
        finally:
            release_reply.set()
        refuse("sender_enrollment_interrupted", pending.result, 8)
        assert observer.result(timeout=8) == "before-reply-cutoff"

        publication.write_bytes(floor_one)
        assert "sender_enrollment_unavailable" in cli("publish-sender", publication, succeeds=False)
        write_enrollment(publication, 4, [primary_route])
        assert "sender_enrollment_unavailable" in cli("publish-sender", publication, succeeds=False)
        fresh = pool.submit(stock_peer, unaffected_port, unaffected)
        assert send("unaffected", "after-rollback")["message"]["messageId"] == "wire-reply"
        assert fresh.result(timeout=8) == "after-rollback"

        publish(5, [primary_route, unaffected_route])
        in_flight, release = Event(), Event()
        admitted_batch = pool.submit(
            stock_peer, unaffected_port, unaffected, received=in_flight, reply=release
        )
        batch = pool.submit(
            asyncio.run,
            channel.send_tasks(
                {
                    "unaffected": envelope("unaffected", "batch-first"),
                    "primary": envelope("primary", "batch-queued"),
                },
                concurrency=1,
            ),
        )
        try:
            assert in_flight.wait(6)
            publish(6, [unaffected_route])
        finally:
            release.set()
        outcomes = batch.result(timeout=8)
        assert outcomes["unaffected"].status == "reply_received"
        assert (outcomes["primary"].status, outcomes["primary"].code) == (
            "not_sent",
            "recipient_enrollment_changed",
        )
        assert admitted_batch.result(timeout=8) == "batch-first"
        assert not select.select([primary_port], [], [], 0)[0]

        expiry = int(time.time()) + 3
        publish(7, [unaffected_route], expires=expiry)
        assert cli("publish-sender", publication)["revision"] == 7
        time.sleep(max(0, expiry - time.time()) + 0.05)
        refuse("sender_enrollment_unavailable", send, "unaffected", "expired")

    assert sorted(recorded) == [
        ("after-rollback", "did:nexus:unaffected", "for-unaffected"),
        ("batch-first", "did:nexus:unaffected", "for-unaffected"),
        ("before-reply-cutoff", "did:nexus:primary", "for-primary"),
        ("unaffected", "did:nexus:unaffected", "for-unaffected"),
    ]


def test_protected_admission_recovery_and_race(tls_fixture, tmp_path):
    transport, root, sender, receiver, partner_root, partner, _ = tls_fixture
    receiver_config, enrollment = tmp_path / "receiver.json", tmp_path / "enrollment.json"
    sender_config, publication = tmp_path / "sender.json", tmp_path / "sender-enrollment.json"
    receiver_db, handler, sink = (
        tmp_path / "receiver.sqlite3",
        tmp_path / "handler.py",
        tmp_path / "sink",
    )
    sink.mkdir()
    handler.write_text(
        "import json, sys\n"
        "from pathlib import Path\n"
        "from uuid import uuid4\n"
        "from nexus_sdk.pq_channel import run_protected_handler\n"
        "def handle(message):\n"
        "    with (Path(sys.argv[1]) / uuid4().hex).open('x', encoding='utf-8') as call:\n"
        "        json.dump([message.sender_did, message.message_id], call)\n"
        "    if message.message_id == 'uncertain':\n"
        "        raise RuntimeError('synthetic failure after admission')\n"
        "    return {'message': {'messageId': 'reply'}}\n"
        "run_protected_handler(handle)\n",
        encoding="utf-8",
    )
    sender_did, recipient_did, partner_did = (
        "did:nexus:sender",
        "did:nexus:receiver",
        "did:nexus:partner",
    )
    sender_record = enroll(sender_did, _CLIENT_URI, root)
    partner_record = enroll(partner_did, _PARTNER_URI, partner_root)
    write_enrollment(enrollment, 1, [sender_record, partner_record])
    receiver_config.write_text(
        json.dumps(
            {
                "profile": "nexus-a2a-pq/1",
                "listen": "127.0.0.1:0",
                "local_did": recipient_did,
                "local_uri": _SERVER_URI,
                "certificate_chain": str(receiver[0]),
                "private_key": str(receiver[1]),
                "enrollment_file": str(enrollment),
                "state_db": str(receiver_db),
                "replay_capacity": 7,
                "sender_replay_capacity": 7,
                "handler": {"executable": sys.executable, "args": [str(handler), str(sink)]},
            }
        ),
        encoding="utf-8",
    )
    initialize_receiver_state(transport, receiver_config)

    def envelope(message_id, did=sender_did):
        return {
            "sender": {"agent_did": did},
            "recipient": {"agent_did": recipient_did},
            "message_id": message_id,
            "content": {"goal": "A synthetic request. Do not include this in admission recovery."},
        }

    def static_channel(address, did, uri, credentials):
        return PostQuantumAgentChannel(
            transport,
            WorkloadCredentials(did, uri, *credentials),
            {
                "first": EnrolledAgentPeer(
                    recipient_did, _SERVER_URI, f"https://{address}/message:send", root
                )
            },
            timeout=8,
        )

    def publish_sender(first, second):
        sender_config.write_text(
            json.dumps(
                {
                    "profile": "nexus-a2a-pq/1",
                    "local_did": sender_did,
                    "local_uri": _CLIENT_URI,
                    "certificate_chain": str(sender[0]),
                    "private_key": str(sender[1]),
                    "state_db": str(tmp_path / "sender.sqlite3"),
                }
            ),
            encoding="utf-8",
        )
        subprocess.run(
            [transport, "init-sender", sender_config], capture_output=True, timeout=6, check=True
        )
        write_enrollment(
            publication,
            1,
            [
                {
                    "name": name,
                    "agent_did": recipient_did,
                    "workload_uri": _SERVER_URI,
                    "endpoint": f"https://{address}/message:send",
                    "trust_bundle": str(root),
                }
                for name, address in (("first", first), ("second", second))
            ],
        )
        subprocess.run(
            [transport, "publish-sender", sender_config, publication],
            capture_output=True,
            timeout=6,
            check=True,
        )

    def check_as_wrong_sender(address):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_3
        context.set_groups("X25519MLKEM768")
        context.set_alpn_protocols(["http/1.1"])
        context.load_verify_locations(cafile=root)
        context.load_cert_chain(*partner)
        host, port = address.split(":")
        body = json.dumps(
            {
                "profile": "nexus-a2a-pq/1",
                "messageId": "blocked",
                "nexusSenderDID": sender_did,
                "nexusRecipientDID": recipient_did,
            }
        ).encode()
        with (
            socket.create_connection((host, int(port)), timeout=5) as raw,
            context.wrap_socket(raw, server_hostname=host) as wire,
        ):
            wire.sendall(
                b"POST /nexus/message-admission:check HTTP/1.1\r\nHost: localhost\r\n"
                b"A2A-Version: 1.0\r\nContent-Type: application/json\r\n"
                + f"Content-Length: {len(body)}\r\n\r\n".encode()
                + body
            )
            with HTTPResponse(wire) as response:
                response.begin()
                assert response.status == 403
                assert json.loads(response.read())["code"] == "enrollment_mismatch"

    with running_receiver(transport, receiver_config) as first:
        client = static_channel(first, sender_did, _CLIENT_URI, sender)
        assert asyncio.run(client.send_task(envelope("older"), "first")) == {
            "message": {"messageId": "reply"}
        }

    # Recreate the version 1 schema with a real admission and a persisted enrollment.
    with closing(sqlite3.connect(receiver_db)) as connection, connection:
        connection.execute("DROP TABLE sender_admission_count")
        connection.execute("ALTER TABLE admitted_message DROP COLUMN disposition")
        connection.execute("PRAGMA user_version = 1")

    async def race(client, original):
        return await asyncio.gather(
            client.send_task(original, "first"),
            client.fence_admission(original, "second"),
            return_exceptions=True,
        )

    application_calls = {
        (sender_did, "older"),
        (partner_did, "blocked"),
        (sender_did, "replacement"),
        (sender_did, "uncertain"),
    }
    with (
        running_receiver(transport, receiver_config) as first,
        running_receiver(transport, receiver_config) as second,
    ):
        publish_sender(first, second)
        client = PostQuantumAgentChannel(transport, sender_config=sender_config, timeout=8)
        other = static_channel(first, partner_did, _PARTNER_URI, partner)
        with closing(sqlite3.connect(receiver_db)) as db:
            before = db.execute("SELECT COUNT(*) FROM admitted_message").fetchone()
        ready = asyncio.run(client.check_route(
            "first", sender_did=sender_did, recipient_did=recipient_did
        ))
        assert ready.enrollment_revision == 1
        assert ready.recipient_did == recipient_did
        assert ready.transport_evidence.key_exchange_group == "X25519MLKEM768"
        cli = Path(__file__).resolve().parents[3] / "transport/qualification/transport_probe.py"
        result = subprocess.run(
            [
                sys.executable, cli, "check", "--transport", transport,
                "--sender-config", sender_config, "--peer", "second",
                "--sender-did", sender_did, "--recipient-did", recipient_did,
            ],
            check=True, capture_output=True, timeout=8,
        )
        observation = json.loads(result.stdout)
        assert observation["kind"] == "route_check_passed"
        assert observation["enrollment_revision"] == 1
        assert observation["message_id"] != ready.probe_id
        with closing(sqlite3.connect(receiver_db)) as db:
            assert db.execute("SELECT COUNT(*) FROM admitted_message").fetchone() == before
        blocked = envelope("blocked")
        migrated = asyncio.run(client.check_admission(envelope("older"), "second"))
        assert (migrated.admission, migrated.enrollment_revision) == ("admitted", 1)
        assert (
            asyncio.run(client.fence_admission(envelope("older"), "first")).admission == "admitted"
        )
        assert asyncio.run(client.check_admission(blocked, "first")).admission == "not_recorded"

        fence = asyncio.run(client.fence_admission(blocked, "second"))
        assert (fence.admission, fence.message_id, fence.recipient_did) == (
            "fenced",
            "blocked",
            recipient_did,
        )
        assert asyncio.run(client.check_admission(blocked, "first")) == fence
        assert asyncio.run(client.fence_admission(blocked, "first")) == fence
        with pytest.raises(ProtectedChannelError) as denial:
            asyncio.run(client.send_task(blocked, "first"))
        assert denial.value.code == "message_fenced"
        replacement = {**blocked, "message_id": "replacement"}
        exchange = asyncio.run(client.send_task_with_evidence(replacement, "first"))
        assert exchange.response["message"]["messageId"] == "reply"
        assert exchange.transport_evidence.key_exchange_group == "X25519MLKEM768"
        check_as_wrong_sender(first)

        other_message = envelope("blocked", partner_did)
        assert (
            asyncio.run(other.check_admission(other_message, "first")).admission == "not_recorded"
        )
        assert (
            asyncio.run(other.send_task(other_message, "first"))["message"]["messageId"] == "reply"
        )

        for message_id in ("race-1", "race-2"):
            message, decision = asyncio.run(race(client, envelope(message_id)))
            if decision.admission == "fenced":
                assert isinstance(message, ProtectedChannelError)
                assert message.code == "message_fenced"
            else:
                assert decision.admission == "admitted"
                assert message == {"message": {"messageId": "reply"}}
                application_calls.add((sender_did, message_id))

        with pytest.raises(ProtectedChannelError) as uncertain:
            asyncio.run(client.send_task(envelope("uncertain"), "first"))
        assert uncertain.value.code == "handler_failed"
        assert (
            asyncio.run(client.check_admission(envelope("uncertain"), "second")).admission
            == "admitted"
        )

        beyond = envelope("over-capacity")
        with pytest.raises(ProtectedChannelError) as full:
            asyncio.run(client.fence_admission(beyond, "first"))
        assert full.value.code == "replay_capacity_exhausted"
        assert asyncio.run(client.check_admission(beyond, "first")).admission == "not_recorded"

        write_enrollment(enrollment, 2, [sender_record])
        with pytest.raises(ProtectedChannelError) as withdrawn:
            asyncio.run(other.check_route(
                "first", sender_did=partner_did, recipient_did=recipient_did
            ))
        assert withdrawn.value.code in {"handshake_rejected", "response_rejected"}
        assert asyncio.run(client.check_admission(blocked, "second")).enrollment_revision == 2

    with running_receiver(transport, receiver_config) as restarted:
        client = static_channel(restarted, sender_did, _CLIENT_URI, sender)
        assert asyncio.run(client.check_admission(blocked, "first")).admission == "fenced"
        with pytest.raises(ProtectedChannelError) as denial:
            asyncio.run(client.send_task(blocked, "first"))
        assert denial.value.code == "message_fenced"

    observed = [tuple(json.loads(call.read_bytes())) for call in sink.iterdir()]
    assert sorted(observed) == sorted(application_calls)


@pytest.mark.parametrize("protection", ["connections", "records", "handshakes"])
def test_receiver_limits_follow_authenticated_sender(wire_pki, tmp_path, protection):
    transport, alpha, beta, issue = wire_pki
    first_uri = "spiffe://local.example/agents/first"
    alias_uri = "spiffe://partner.example/agents/alias"
    good_uri = "spiffe://partner.example/agents/healthy"
    first = issue("limits-first", first_uri, "clientAuth", "31", alpha)
    alias = issue("limits-alias", alias_uri, "clientAuth", "32", beta)
    healthy = issue("limits-healthy", good_uri, "clientAuth", "33", beta)
    receiver = issue("limits-receiver", _SERVER_URI, "serverAuth", "34", alpha)
    sender_did, other_did, receiver_did = (
        "did:nexus:sender",
        "did:nexus:healthy",
        "did:nexus:receiver",
    )
    state_db, config, enrollment = (
        tmp_path / "receiver.sqlite3",
        tmp_path / "receiver.json",
        tmp_path / "enrollment.json",
    )
    sink, handler = tmp_path / "calls", tmp_path / "handler.py"
    sink.mkdir()
    handler.write_text(
        "import json, sys\n"
        "from pathlib import Path\n"
        "from uuid import uuid4\n"
        "from nexus_sdk.pq_channel import run_protected_handler\n"
        "def handle(message):\n"
        "    with (Path(sys.argv[1]) / uuid4().hex).open('x', encoding='utf-8') as call:\n"
        "        json.dump([message.sender_did, message.message_id], call)\n"
        "    return {'message': {'messageId': 'reply'}}\n"
        "run_protected_handler(handle)\n",
        encoding="utf-8",
    )
    write_enrollment(
        enrollment,
        1,
        [
            enroll(sender_did, first_uri, alpha[0]),
            enroll(sender_did, alias_uri, beta[0]),
            enroll(other_did, good_uri, beta[0]),
        ],
    )
    handshake_limits = {"handshake_ip_limit": 1, "handshake_timeout_ms": 5000}
    config.write_text(
        json.dumps(
            {
                "profile": "nexus-a2a-pq/1",
                "listen": "127.0.0.1:0",
                "local_did": receiver_did,
                "local_uri": _SERVER_URI,
                "certificate_chain": str(receiver[0]),
                "private_key": str(receiver[1]),
                "enrollment_file": str(enrollment),
                "state_db": str(state_db),
                "replay_capacity": 8,
                **(handshake_limits if protection == "handshakes" else {}),
                "handler": {"executable": sys.executable, "args": [str(handler), str(sink)]},
            }
        ),
        encoding="utf-8",
    )
    initialize_receiver_state(transport, config)

    def task(message_id, did=sender_did):
        return {
            "sender": {"agent_did": did},
            "recipient": {"agent_did": receiver_did},
            "message_id": message_id,
            "content": {"goal": "Counter only"},
        }

    def channel(address, did=sender_did, uri=first_uri, credentials=first):
        return PostQuantumAgentChannel(
            transport,
            WorkloadCredentials(did, uri, *credentials),
            {
                "receiver": EnrolledAgentPeer(
                    receiver_did, _SERVER_URI, f"https://{address}/message:send", alpha[0]
                )
            },
            timeout=8,
        )

    def blocked(operation, message, code):
        with pytest.raises(ProtectedChannelError) as refusal:
            asyncio.run(operation(message, "receiver"))
        assert refusal.value.code == code

    def open_tls(stack, address, credentials, *, source=None):
        host, port = address.split(":")
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_3
        context.set_groups("X25519MLKEM768")
        context.set_alpn_protocols(["http/1.1"])
        context.load_verify_locations(cafile=alpha[0])
        context.load_cert_chain(*credentials)
        raw = stack.enter_context(
            socket.create_connection((host, int(port)), timeout=5, source_address=source)
        )
        return stack.enter_context(context.wrap_socket(raw, server_hostname=host))

    def open_slow_connection(stack, address, credentials, *, source=None):
        connection = open_tls(stack, address, credentials, source=source)
        connection.sendall(
            b"POST /message:send HTTP/1.1\r\nHost: localhost\r\nA2A-Version: 1.0\r\n"
            b"Content-Type: application/a2a+json\r\nContent-Length: 12\r\n"
            b"Expect: 100-continue\r\n\r\n"
        )
        with connection.makefile("rb") as response:
            assert response.readline().startswith(b"HTTP/1.1 100 ")
            assert response.readline() == b"\r\n"

    if protection == "handshakes":
        def assert_closed(connection, timeout):
            connection.settimeout(timeout)
            try:
                assert connection.recv(1) == b""
            except ConnectionResetError:
                pass

        def observe(_pid, readiness):
            assert readiness["handshake_ip_limit"] == handshake_limits["handshake_ip_limit"]
            assert readiness["handshake_timeout_ms"] == handshake_limits["handshake_timeout_ms"]

        with running_receiver(transport, config, observe=observe) as address, ExitStack() as sockets:
            host, port = address.split(":")
            endpoint = (host, int(port))
            pending = sockets.enter_context(socket.create_connection(endpoint, timeout=5))
            with socket.create_connection(endpoint, timeout=5) as overflow:
                assert_closed(overflow, 2)

            source = ("127.0.0.2", 0)
            open_slow_connection(sockets, address, healthy, source=source)
            healthy_connection = open_tls(sockets, address, healthy, source=source)
            body = json.dumps({
                "message": {
                    "role": "ROLE_USER",
                    "messageId": "healthy-during-handshake",
                    "parts": [{"text": "Synthetic request"}],
                    "metadata": {
                        "nexusSenderDID": other_did, "nexusRecipientDID": receiver_did,
                    },
                },
            }).encode()
            healthy_connection.sendall(
                b"POST /message:send HTTP/1.1\r\nHost: localhost\r\nA2A-Version: 1.0\r\n"
                b"Content-Type: application/a2a+json\r\n"
                + f"Content-Length: {len(body)}\r\n\r\n".encode()
                + body
            )
            with HTTPResponse(healthy_connection) as reply:
                reply.begin()
                assert reply.status == 200
                assert json.loads(reply.read())["message"]["messageId"] == "reply"
            assert not select.select([pending], [], [], 0)[0]
            assert_closed(pending, 6)
            resumed = asyncio.run(channel(address).send_task(task("after-timeout"), "receiver"))
            assert resumed["message"]["messageId"] == "reply"

        assert sorted(json.loads(call.read_bytes()) for call in sink.iterdir()) == [
            [other_did, "healthy-during-handshake"],
            [sender_did, "after-timeout"],
        ]
        return

    if protection == "connections":
        with running_receiver(transport, config) as address, ExitStack() as connections:
            for credentials in (first, first, alias, alias):
                open_slow_connection(connections, address, credentials)

            blocked(
                channel(address, sender_did, alias_uri, alias).send_task,
                task("overflow"),
                "sender_concurrency_exhausted",
            )
            other = channel(address, other_did, good_uri, healthy)
            assert (
                asyncio.run(other.send_task(task("healthy", other_did), "receiver"))["message"][
                    "messageId"
                ]
                == "reply"
            )
            connections.close()
            resumed = asyncio.run(channel(address).send_task(task("after-close"), "receiver"))
            assert resumed["message"]["messageId"] == "reply"
        assert sorted(json.loads(call.read_bytes()) for call in sink.iterdir()) == [
            [other_did, "healthy"],
            [sender_did, "after-close"],
        ]
        return

    with running_receiver(transport, config) as previous:
        asyncio.run(channel(previous).send_task(task("legacy"), "receiver"))
    # Prior stores contain the combined replay hash and the global count.
    with closing(sqlite3.connect(state_db)) as connection, connection:
        connection.execute("DROP TABLE IF EXISTS sender_admission_count")
        connection.execute("PRAGMA user_version = 2")

    with running_receiver(transport, config) as one, running_receiver(transport, config) as two:
        original = channel(one)
        alias_client = channel(two, sender_did, alias_uri, alias)
        assert (
            asyncio.run(original.check_admission(task("legacy"), "receiver")).admission
            == "admitted"
        )
        asyncio.run(original.send_task(task("new-1"), "receiver"))
        assert (
            asyncio.run(alias_client.fence_admission(task("new-2"), "receiver")).admission
            == "fenced"
        )
        asyncio.run(alias_client.send_task(task("new-3"), "receiver"))

        async def compete():
            return await asyncio.gather(
                original.send_task(task("last-send"), "receiver"),
                alias_client.fence_admission(task("last-fence"), "receiver"),
                return_exceptions=True,
            )

        results = asyncio.run(compete())
        refusals = [result for result in results if isinstance(result, ProtectedChannelError)]
        assert [result.code for result in refusals] == ["sender_replay_capacity_exhausted"]
        winner = "last-fence" if isinstance(results[0], ProtectedChannelError) else "last-send"
        blocked(alias_client.send_task, task("overflow"), "sender_replay_capacity_exhausted")
        blocked(alias_client.fence_admission, task("overflow"), "sender_replay_capacity_exhausted")
        assert asyncio.run(
            alias_client.check_admission(task("overflow"), "receiver")
        ).admission == ("not_recorded")

    with running_receiver(transport, config) as restarted:
        blocked(
            channel(restarted).send_task, task("after-restart"), "sender_replay_capacity_exhausted"
        )
        good = channel(restarted, other_did, good_uri, healthy)
        for message_id in ("healthy-1", "healthy-2", "healthy-3"):
            assert (
                asyncio.run(good.send_task(task(message_id, other_did), "receiver"))["message"][
                    "messageId"
                ]
                == "reply"
            )
        blocked(good.fence_admission, task("globally-full", other_did), "replay_capacity_exhausted")

    expected = [
        (sender_did, "legacy"),
        (sender_did, "new-1"),
        (sender_did, "new-3"),
        (other_did, "healthy-1"),
        (other_did, "healthy-2"),
        (other_did, "healthy-3"),
    ]
    if winner == "last-send":
        expected.append((sender_did, winner))
    assert sorted(tuple(json.loads(call.read_bytes())) for call in sink.iterdir()) == sorted(
        expected
    )


@pytest.mark.skipif(os.environ.get("NEXUS_PQ_BENCHMARK") != "1", reason="opt-in measurement")
def test_measure_protected_transport(tls_fixture, wire_pki_factory, tmp_path):
    import psutil

    from .pq_transport_benchmark import (
        HANDLER_DELAY_SECONDS,
        measure_deliveries,
        measure_handshakes,
    )

    transport, root, sender, receiver, partner_root, partner, _ = tls_fixture
    _, authority, issue = wire_pki_factory
    classical_root = authority("measurement-classical-root", classical=True)
    classical_client = issue(
        "measurement-ec-client", _CLIENT_URI, "clientAuth", "51", classical_root, classical=True
    )
    classical_server = issue(
        "measurement-ec-server", _SERVER_URI, "serverAuth", "52", classical_root, classical=True
    )
    comparisons = {
        "classical_x25519_and_ecdsa_p256": measure_handshakes(
            "X25519", classical_root[0], classical_client, classical_server
        ),
        "hybrid_x25519_mlkem768_and_ml_dsa_65": measure_handshakes(
            "X25519MLKEM768", root, sender, receiver
        ),
    }

    sink = tmp_path / "calls"
    sink.mkdir()
    handler = tmp_path / "measurement_handler.py"
    handler.write_text(
        "import hashlib, json, sys, time\n"
        "from pathlib import Path\n"
        "from uuid import uuid4\n"
        "from nexus_sdk.pq_channel import run_protected_handler\n"
        "def handle(message):\n"
        "    text = message.body['message']['parts'][0]['text']\n"
        "    digest = hashlib.sha256(text.encode()).hexdigest()\n"
        "    path = Path(sys.argv[1]) / (uuid4().hex + '.json')\n"
        "    staging = path.with_suffix('.tmp')\n"
        "    staging.write_text(json.dumps([message.sender_did, message.message_id, digest]), encoding='utf-8')\n"
        "    staging.replace(path)\n"
        f"    time.sleep({HANDLER_DELAY_SECONDS})\n"
        "    return {'message': {'messageId': message.message_id, 'role': 'ROLE_AGENT', 'parts': [{'text': digest}]}}\n"
        "run_protected_handler(handle)\n",
        encoding="utf-8",
    )
    sender_did, partner_did = "did:nexus:sender", "did:nexus:partner"
    enrollment, config = tmp_path / "enrollment.json", tmp_path / "receiver.json"
    write_enrollment(
        enrollment,
        1,
        [enroll(sender_did, _CLIENT_URI, root), enroll(partner_did, _PARTNER_URI, partner_root)],
        valid_until=int(time.time()) + 240,
    )
    config.write_text(
        json.dumps(
            {
                "profile": "nexus-a2a-pq/1",
                "listen": "127.0.0.1:0",
                "local_did": "did:nexus:receiver",
                "local_uri": _SERVER_URI,
                "certificate_chain": str(receiver[0]),
                "private_key": str(receiver[1]),
                "enrollment_file": str(enrollment),
                "state_db": str(tmp_path / "receiver.sqlite3"),
                "handler": {"executable": sys.executable, "args": [str(handler), str(sink)]},
            }
        ),
        encoding="utf-8",
    )
    observation = {}

    def observe(pid, reading):
        observation.update(
            process=psutil.Process(pid),
            limits={
                key: reading[key]
                for key in (
                    "connection_limit",
                    "sender_connection_limit",
                    "handshake_ip_limit",
                    "handshake_timeout_ms",
                    "replay_capacity",
                    "sender_replay_capacity",
                )
            },
        )

    initialize_receiver_state(transport, config)
    with running_receiver(transport, config, observe=observe) as address:
        data = asyncio.run(
            measure_deliveries(
                tmp_path=tmp_path,
                transport=transport,
                address=address,
                recipient_uri=_SERVER_URI,
                root=root,
                senders=[(sender_did, _CLIENT_URI, *sender), (partner_did, _PARTNER_URI, *partner)],
                sink=sink,
                process=observation["process"],
                psutil=psutil,
            )
        )
    data.update(
        receiver_limits=observation["limits"],
        stock_openssl_handshakes=comparisons,
        process_inspector_version=psutil.__version__,
    )
    print("NEXUS_PQ_MEASUREMENT", json.dumps(data, sort_keys=True))


@pytest.mark.parametrize("rotate_issuer", [False, True], ids=["leaf", "issuer"])
def test_live_credential_rotation_preserves_peer_and_retires_old_certificate(
    wire_pki, tmp_path, rotate_issuer
):
    transport, alpha, beta, issue = wire_pki
    new_issuer = beta if rotate_issuer else alpha
    old_client = issue("rotation-client-old", _CLIENT_URI, "clientAuth", "61", alpha)
    new_client = issue("rotation-client-new", _CLIENT_URI, "clientAuth", "62", new_issuer)
    old_server = issue("rotation-server-old", _SERVER_URI, "serverAuth", "63", alpha)
    new_server = issue("rotation-server-new", _SERVER_URI, "serverAuth", "64", new_issuer)
    overlap = alpha[0]
    if rotate_issuer:
        overlap = tmp_path / "overlap-roots.pem"
        overlap.write_bytes(alpha[0].read_bytes() + beta[0].read_bytes())

    def pin(credentials):
        return hashlib.sha384(
            ssl.PEM_cert_to_DER_cert(credentials[0].read_text(encoding="ascii"))
        ).hexdigest()

    sender_did, receiver_did = "did:nexus:sender", "did:nexus:receiver"
    enrollment = tmp_path / "receiver-enrollment.json"
    receiver_config = tmp_path / "receiver.json"
    sender_config = tmp_path / "sender.json"
    sender_db = tmp_path / "sender.sqlite3"
    publication = tmp_path / "sender-enrollment.json"
    sink, handler = tmp_path / "calls", tmp_path / "handler.py"
    sink.mkdir()
    handler.write_text(
        "import sys\n"
        "from pathlib import Path\n"
        "from uuid import uuid4\n"
        "from nexus_sdk.pq_channel import run_protected_handler\n"
        "def handle(message):\n"
        "    (Path(sys.argv[1]) / uuid4().hex).write_text(message.message_id, encoding='utf-8')\n"
        "    return {'message': {'messageId': 'reply'}}\n"
        "run_protected_handler(handle)\n",
        encoding="utf-8",
    )

    def write_receiver(credentials):
        receiver_config.write_text(
            json.dumps(
                {
                    "profile": "nexus-a2a-pq/1",
                    "listen": "127.0.0.1:0",
                    "local_did": receiver_did,
                    "local_uri": _SERVER_URI,
                    "certificate_chain": str(credentials[0]),
                    "private_key": str(credentials[1]),
                    "enrollment_file": str(enrollment),
                    "state_db": str(tmp_path / "receiver.sqlite3"),
                    "require_leaf_pins": True,
                    "handler": {"executable": sys.executable, "args": [str(handler), str(sink)]},
                }
            ),
            encoding="utf-8",
        )

    def receive_pins(revision, *credentials, issuer=alpha[0]):
        write_enrollment(
            enrollment,
            revision,
            [
                {
                    **enroll(sender_did, _CLIENT_URI, issuer),
                    "leaf_sha384": [pin(item) for item in credentials],
                }
            ],
        )

    def write_sender(credentials, *, required=True):
        sender_config.write_text(
            json.dumps(
                {
                    "profile": "nexus-a2a-pq/1",
                    "local_did": sender_did,
                    "local_uri": _CLIENT_URI,
                    "certificate_chain": str(credentials[0]),
                    "private_key": str(credentials[1]),
                    "state_db": str(sender_db),
                    "require_leaf_pins": required,
                }
            ),
            encoding="utf-8",
        )

    def command(action, *args, succeeds=True):
        result = subprocess.run(
            [transport, action, sender_config, *args], capture_output=True, timeout=6
        )
        assert (result.returncode == 0) == succeeds, result.stderr.decode()
        return result

    def publish(revision, address, pin_fields, *, succeeds=True, issuer=alpha[0]):
        write_enrollment(
            publication,
            revision,
            [
                {
                    "name": "receiver",
                    "agent_did": receiver_did,
                    "workload_uri": _SERVER_URI,
                    "endpoint": f"https://{address}/message:send",
                    "trust_bundle": str(issuer),
                    **pin_fields,
                }
            ],
        )
        outcome = command("publish-sender", publication, succeeds=succeeds)
        if succeeds:
            assert json.loads(outcome.stdout)["revision"] == revision
        else:
            assert b"invalid_configuration" in outcome.stderr

    client = PostQuantumAgentChannel(transport, sender_config=sender_config, timeout=8)

    def send(message_id):
        return asyncio.run(
            client.send_task(
                {
                    "sender": {"agent_did": sender_did},
                    "recipient": {"agent_did": receiver_did},
                    "message_id": message_id,
                    "content": {"goal": "Synthetic certificate rotation"},
                },
                "receiver",
            )
        )

    def blocked(message_id, *codes):
        with pytest.raises(ProtectedChannelError) as caught:
            send(message_id)
        assert caught.value.code in codes

    def old_socket(address):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_3
        context.set_groups("X25519MLKEM768")
        context.set_alpn_protocols(["http/1.1"])
        context.load_verify_locations(cafile=alpha[0])
        context.load_cert_chain(*old_client)
        host, port = address.split(":")
        raw = socket.create_connection((host, int(port)), timeout=5)
        return context.wrap_socket(raw, server_hostname=host)

    write_receiver(old_server)
    receive_pins(1, old_client, new_client, issuer=overlap)
    initialize_receiver_state(transport, receiver_config)
    write_sender(old_client, required=False)
    command("init-sender")

    with running_receiver(transport, receiver_config) as address:
        publish(1, address, {})
        with closing(sqlite3.connect(sender_db)) as db, db:
            db.execute("ALTER TABLE route DROP COLUMN leaf_pins")
            db.execute("PRAGMA user_version = 1")
        write_sender(old_client)
        blocked("unpinned-legacy", "sender_enrollment_unavailable")
        for invalid in ({}, {"leaf_sha384": []}, {"leaf_sha384": None}, {"leaf_sha384": ["0"]}):
            publish(2, address, invalid, succeeds=False)
        publish(2, address, {"leaf_sha384": [pin(new_server)]})
        blocked("unapproved-server", "handshake_rejected")
        publish(3, address, {"leaf_sha384": [pin(old_server)]}, issuer=beta[0])
        blocked("unapproved-issuer", "handshake_rejected")
        assert not list(sink.iterdir())

        server_pins = [pin(old_server), pin(new_server)]
        publish(4, address, {"leaf_sha384": server_pins}, issuer=overlap)
        assert send("overlap-old")["message"]["messageId"] == "reply"
        write_sender(new_client)
        assert send("overlap-new")["message"]["messageId"] == "reply"

        with old_socket(address) as connection:
            body = json.dumps(
                {
                    "message": {
                        "role": "ROLE_USER",
                        "messageId": "pending-old",
                        "parts": [{"text": "Must not reach handler"}],
                        "metadata": {
                            "nexusSenderDID": sender_did,
                            "nexusRecipientDID": receiver_did,
                        },
                    }
                }
            ).encode()
            connection.sendall(
                b"POST /message:send HTTP/1.1\r\nHost: localhost\r\nA2A-Version: 1.0\r\n"
                b"Content-Type: application/a2a+json\r\nExpect: 100-continue\r\n"
                + f"Content-Length: {len(body)}\r\n\r\n".encode()
            )
            with connection.makefile("rb") as ready:
                assert ready.readline().startswith(b"HTTP/1.1 100 ")
                assert ready.readline() == b"\r\n"
            if rotate_issuer:
                # Keep the old pin to prove the issuer removal itself blocks the old chain.
                receive_pins(2, old_client, new_client, issuer=new_issuer[0])
            else:
                receive_pins(2, new_client)
            connection.sendall(body)
            with HTTPResponse(connection) as denied:
                denied.begin()
                assert denied.status == 403
                assert json.loads(denied.read())["code"] == "enrollment_changed"

        write_sender(old_client)
        blocked("retired-client", "handshake_rejected", "response_rejected")
        write_sender(new_client)
        assert send("new-client-only")["message"]["messageId"] == "reply"
        approved_pins = server_pins if rotate_issuer else [pin(new_server)]
        publish(5, address, {"leaf_sha384": approved_pins}, issuer=new_issuer[0])
        blocked("retired-server", "handshake_rejected")

    write_receiver(new_server)
    with running_receiver(transport, receiver_config) as address:
        publish(6, address, {"leaf_sha384": [pin(new_server)]}, issuer=new_issuer[0])
        if rotate_issuer:
            write_sender(old_client)
            blocked("retired-issuer-after-restart", "handshake_rejected", "response_rejected")
            write_sender(new_client)
        assert send("rotated-both")["message"]["messageId"] == "reply"

    assert sorted(call.read_text(encoding="utf-8") for call in sink.iterdir()) == sorted(
        {"overlap-old", "overlap-new", "new-client-only", "rotated-both"}
    )


def test_staggered_cutoff_across_independent_receivers(wire_pki, tmp_path):
    transport, alpha, beta, issue = wire_pki
    old = issue("fleet-old", _CLIENT_URI, "clientAuth", "71", alpha)
    new = issue("fleet-new", _CLIENT_URI, "clientAuth", "72", alpha)
    healthy = issue("fleet-healthy", _PARTNER_URI, "clientAuth", "73", beta)
    blocked_did, healthy_did = "did:nexus:rotating", "did:nexus:healthy"
    probe = [sys.executable, Path(__file__).resolve().parents[3] /
             "transport/qualification/transport_probe.py"]

    def fingerprint(credentials):
        certificate = ssl.PEM_cert_to_DER_cert(credentials[0].read_text(encoding="ascii"))
        return hashlib.sha384(certificate).hexdigest()

    def peer(did, uri, issuer, credentials):
        return {
            **enroll(did, uri, issuer[0]),
            "leaf_sha384": [fingerprint(credentials)],
        }

    def boot(stack, name, issuer, serial):
        folder = tmp_path / name
        folder.mkdir()
        uri = f"spiffe://{name}.example/agent/receiver"
        did = f"did:nexus:{name}"
        certificate, key = issue(f"fleet-{name}", uri, "serverAuth", serial, issuer)
        snapshot, config, state = (folder / name for name in ("enrollment.json", "config.json", "db"))
        sink, log = folder / "calls", folder / "audit.jsonl"
        sink.mkdir()
        config.write_text(
            json.dumps({
                "profile": "nexus-a2a-pq/1",
                "listen": "127.0.0.1:0",
                "local_did": did,
                "local_uri": uri,
                "certificate_chain": str(certificate),
                "private_key": str(key),
                "enrollment_file": str(snapshot),
                "state_db": str(state),
                "require_leaf_pins": True,
                "handler": {
                    "executable": sys.executable,
                    "args": [str(probe[1]), "receive", "--ledger", str(sink)],
                    "include_transport_evidence": True,
                },
            }),
            encoding="utf-8",
        )
        write_enrollment(snapshot, 1, [peer(blocked_did, _CLIENT_URI, alpha, old), healthy_peer])
        initialize_receiver_state(transport, config)
        audit = stack.enter_context(log.open("wb"))
        address = stack.enter_context(running_receiver(transport, config, audit=audit))
        route = EnrolledAgentPeer(did, uri, f"https://{address}/message:send", issuer[0])
        return snapshot, state, log, sink, fingerprint((certificate, key)), route

    def initialize_sender(name, did, uri, credentials, nodes):
        config = tmp_path / f"{name}-sender.json"
        config.write_text(
            json.dumps({
                "profile": "nexus-a2a-pq/1",
                "local_did": did,
                "local_uri": uri,
                "certificate_chain": str(credentials[0]),
                "private_key": str(credentials[1]),
                "state_db": str(tmp_path / f"{name}-sender.db"),
                "require_leaf_pins": True,
            }),
            encoding="utf-8",
        )
        publication = tmp_path / f"{name}-sender-enrollment.json"
        write_enrollment(publication, 1, [
            {
                **enroll(route.agent_did, route.workload_uri, route.trust_bundle),
                "name": route.agent_did.rsplit(":", 1)[1],
                "endpoint": route.endpoint,
                "leaf_sha384": [pin],
            }
            for *_, pin, route in nodes
        ])
        subprocess.run([transport, "init-sender", config], check=True, capture_output=True, timeout=5)
        subprocess.run(
            [transport, "publish-sender", config, publication],
            check=True, capture_output=True, timeout=5,
        )
        return config, did

    observed = {}
    planned, outbound = [], []

    def retain_probe(record, enrollment_revision, expect):
        outbound.append(record)
        planned.append({
            "message_id": record["message_id"],
            "sender_did": record["sender_did"],
            "recipient_did": record["recipient_did"],
            "sender_host": "loopback",
            "receiver_host": "loopback",
            "enrollment_revision": enrollment_revision,
            "expect": expect,
        })

    def send(node, sender, revision=None):
        _, _, _, sink, _, route = node
        config, did = sender
        probe_id = str(uuid4())
        completed = subprocess.run(
            [*probe, "send", "--transport", transport, "--sender-config", config,
             "--peer", route.agent_did.rsplit(":", 1)[1], "--sender-did", did,
             "--recipient-did", route.agent_did, "--message-id", probe_id],
            capture_output=True, timeout=8,
        )
        assert completed.stdout, completed.stderr.decode()
        record = json.loads(completed.stdout)
        assert record["message_id"] == probe_id
        if revision is None:
            assert completed.returncode == 2
            assert record["kind"] == "sender_error"
            assert record["code"] in {"handshake_rejected", "response_rejected"}
            return
        assert completed.returncode == 0, record
        assert record["kind"] == "sender_reply"
        assert record["transport"]["direction"] == "outbound"
        observed[probe_id] = sink, did, route.agent_did, revision
        retain_probe(record, revision, "reply")

    def hold_command(node, probe_id, *, wrong_pin=False):
        *_, pin, route = node
        return [
            *probe, "hold", "--endpoint", route.endpoint, "--peer-roots", route.trust_bundle,
            "--peer-uri", route.workload_uri, "--peer-leaf-sha384", "0" * 96 if wrong_pin else pin,
            "--certificate", old[0], "--key", old[1], "--sender-did", blocked_did,
            "--recipient-did", route.agent_did, "--message-id", probe_id,
        ]

    def begin_pending(stack, node):
        probe_id = str(uuid4())
        process = stack.enter_context(subprocess.Popen(
            hold_command(node, probe_id),
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ))
        stack.callback(process.kill)
        with ThreadPoolExecutor(max_workers=1) as pool:
            try:
                line = pool.submit(process.stdout.readline).result(timeout=7)
            except TimeoutError:
                process.kill()
                raise
        assert line, process.stderr.read().decode()
        record = json.loads(line)
        assert record["kind"] == "request_held", record
        assert record["message_id"] == probe_id
        assert record["key_exchange_group"].lower() == "x25519mlkem768"
        return process, probe_id

    def retire(node, pending, senders):
        snapshot, state, log, _, _, route = node
        # Different receivers have different revision histories.
        revision = 2 if route.agent_did == "did:nexus:alpha" else 5
        write_enrollment(
            snapshot, revision, [peer(blocked_did, _CLIENT_URI, alpha, new), healthy_peer]
        )
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            lines = log.read_bytes().splitlines(keepends=True)
            acknowledgements = [json.loads(line) for line in lines if line.endswith(b"\n")]
            if any(item.get("revision") == revision for item in acknowledgements):
                break
            time.sleep(0.05)
        else:
            pytest.fail(f"receiver did not acknowledge revision {revision}")
        (applied,) = [item for item in acknowledgements if item.get("revision") == revision]
        assert applied["status"] == "enrollment_applied"
        assert applied["profile"] == "nexus-a2a-pq/1"
        assert applied["publication_sha384"] == hashlib.sha384(snapshot.read_bytes()).hexdigest()
        with closing(sqlite3.connect(state)) as db:
            floor, fingerprint = db.execute(
                "SELECT revision, fingerprint FROM receiver WHERE id = 1"
            ).fetchone()
        assert int.from_bytes(floor, "big") == revision
        assert applied["enrollment_sha384"] == fingerprint.hex()
        assert applied["applied_at_unix"] <= time.time() < applied["valid_until_unix"]
        process, probe_id = pending
        output, error = process.communicate(b"release\n", timeout=7)
        assert process.returncode == 0, (output, error)
        denied = json.loads(output)
        assert denied["message_id"] == probe_id
        assert (denied["kind"], denied["code"], denied["status"]) == (
            "held_request_refused", "enrollment_changed", 403
        )
        retain_probe(denied, revision, "enrollment_changed")
        send(node, senders[0])
        for sender in senders[1:]:
            send(node, sender, revision)

    healthy_peer = peer(healthy_did, _PARTNER_URI, beta, healthy)
    with ExitStack() as stack:
        first = boot(stack, "alpha", alpha, "74")
        second = boot(stack, "beta", beta, "75")
        nodes = (first, second)
        senders = (
            initialize_sender("old", blocked_did, _CLIENT_URI, old, nodes),
            initialize_sender("new", blocked_did, _CLIENT_URI, new, nodes),
            initialize_sender("healthy", healthy_did, _PARTNER_URI, healthy, nodes),
        )
        wrong_pin = subprocess.run(
            hold_command(first, str(uuid4()), wrong_pin=True),
            input=b"release\n", capture_output=True, timeout=7,
        )
        assert wrong_pin.returncode == 2
        mismatched = json.loads(wrong_pin.stdout)
        assert (mismatched["kind"], mismatched["code"]) == ("probe_incomplete", "peer_tls_mismatch")
        unreleased = subprocess.run(
            hold_command(second, str(uuid4())), input=b"", capture_output=True, timeout=7,
        )
        assert unreleased.returncode == 2
        held, incomplete = [json.loads(line) for line in unreleased.stdout.splitlines()]
        assert held["kind"] == "request_held"
        assert (incomplete["kind"], incomplete["code"]) == ("probe_incomplete", "release_missing")
        for node in nodes:
            send(node, senders[0], 1)
        first_pending = begin_pending(stack, first)
        second_pending = begin_pending(stack, second)
        retire(first, first_pending, senders)
        send(second, senders[0], 1)
        retire(second, second_pending, senders)

    inbound = []
    for *_, sink, _, _ in nodes:
        for record_file in sink.iterdir():
            record = json.loads(record_file.read_bytes())
            assert record["kind"] == "receiver_dispatch"
            assert record["transport"]["direction"] == "inbound"
            assert observed.pop(record["message_id"]) == (
                sink, record["sender_did"], record["recipient_did"], record["enrollment_revision"]
            )
            inbound.append(record)
    assert not observed
    plan_file, observations_file = tmp_path / "plan.json", tmp_path / "observations.json"
    plan_file.write_text(json.dumps({"format": "nexus-pq-delivery-plan/1", "cases": planned}), encoding="utf-8")
    observations_file.write_text(json.dumps({
        "format": "nexus-pq-delivery-observations/1",
        "sources": [
            {"host": "loopback", "role": role, "complete": True, "records": records}
            for role, records in (("sender", outbound), ("receiver", inbound))
        ],
    }), encoding="utf-8")
    checked = subprocess.run(
        [sys.executable, probe[1].with_name("review_delivery.py"),
         "--plan", plan_file, "--observations", observations_file],
        capture_output=True, check=True, timeout=8,
    )
    result = json.loads(checked.stdout)
    assert result["status"] == "passed"
    assert result["counts"] == {"passed": len(planned), "inconclusive": 0, "failed": 0}
    assert result["declared_cross_host_cases"] == 0
