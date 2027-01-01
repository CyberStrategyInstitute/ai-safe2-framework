"""Exercise the compatible binding against an independent local HTTPS server."""

import asyncio
import json
import socket
import ssl
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from uuid import uuid4

import pytest
from nexus_sdk.compatible_a2a import CompatibleAgentRoute, CompatibleRouteError


def agent_card(base, *, binding="HTTP+JSON", version="1.0", tenant="", extensions=(), modes=("text/plain",)):
    return json.dumps({
        "name": "Synthetic peer",
        "supportedInterfaces": [{
            "url": base, "protocolBinding": binding, "protocolVersion": version, "tenant": tenant,
        }],
        "capabilities": {"extensions": list(extensions)},
        "defaultInputModes": list(modes),
    }).encode()


@pytest.mark.parametrize(("card", "status"), [
    (agent_card("https://peer.example/a2a"), "compatible"),
    (agent_card("https://peer.example/a2a/"), "compatible"),
    (agent_card("https://peer.example/a2a//"), "interface_mismatch"),
    (agent_card("https://other.example/a2a"), "interface_mismatch"),
    (agent_card("https://peer.example/a2a", binding="JSONRPC"), "interface_mismatch"),
    (agent_card("https://peer.example/a2a", version="0.3"), "interface_mismatch"),
    (agent_card("https://peer.example/a2a", tenant="workspace-a"), "tenant_required"),
    (agent_card("https://peer.example/a2a", modes=("application/json",)), "text_input_not_advertised"),
    (agent_card("https://peer.example/a2a", extensions=(
        {"uri": "https://private.example/extensions/1", "required": True},
    )), "required_extension_unsupported"),
    (agent_card("https://peer.example/a2a", extensions=(
        {"uri": "https://example.org/extensions/1", "params": {"threshold": 0.5}},
    )), "compatible"),
    (agent_card("https://peer.example/a2a", extensions=(
        {"uri": "https://example.org/extensions/1", "required": "false"},
    )), "invalid_agent_card"),
    (b'{"capabilities":{},"capabilities":{}}', "invalid_agent_card"),
    (b'{"capabilities":{"unknown":NaN}}', "invalid_agent_card"),
    (b"\xff", "invalid_agent_card"),
    (b" " * (64 * 1024 + 1), "invalid_agent_card"),
])
def test_agent_route_check_returns_stable_discovery_outcome(card, status):
    route = CompatibleAgentRoute("https://peer.example/a2a/message:send")
    assert route.check_agent_card(card).value == status


def test_agent_route_check_rejects_ambiguous_matching_interfaces():
    route = CompatibleAgentRoute("https://peer.example/a2a/message:send")
    document = json.loads(agent_card("https://peer.example/a2a"))
    [interface] = document["supportedInterfaces"]
    document["supportedInterfaces"].append({**interface, "tenant": "other"})
    assert route.check_agent_card(json.dumps(document).encode()).value == "ambiguous_interface"


@pytest.fixture
def tls_material(tmp_path):
    pytest.importorskip("httpx")
    pytest.importorskip("cryptography")
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder().subject_name(name).issuer_name(name)
        .public_key(key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5)).not_valid_after(now + timedelta(hours=1))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False)
        .sign(key, hashes.SHA256())
    )
    cert_path = tmp_path / "server.pem"
    key_path = tmp_path / "server-key.pem"
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption(),
    ))
    return cert_path, key_path


@pytest.fixture
def agent_endpoint(tls_material):
    cert_path, key_path = tls_material
    server_tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_tls.minimum_version = ssl.TLSVersion.TLSv1_2
    server_tls.load_cert_chain(cert_path, key_path)
    requests = []

    class AgentHandler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["content-length"]))
            if self.headers["Content-Type"] != "application/a2a+json" or self.headers["A2A-Version"] != "1.0":
                self.send_error(400)
                return
            requests.append((self.path, self.headers["A2A-Version"], self.headers["Authorization"], json.loads(body)))
            if self.path.startswith("/redirect/"):
                self.send_response(307)
                self.send_header("Location", "/other/message:send")
                self.end_headers()
                return
            response = b'{"task":{"id":"agent-task"}}'
            if self.path.startswith("/ambiguous/"):
                response = b'{"task":{"id":"agent-task"},"message":{"messageId":"message-result"}}'
            elif self.path.startswith("/oversize/"):
                response = b" " * (1024 * 1024 + 1)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)

        def log_message(self, *_):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), AgentHandler) as server:
        server.socket = server_tls.wrap_socket(server.socket, server_side=True)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"https://localhost:{server.server_port}", cert_path, requests
        finally:
            server.shutdown()
            thread.join()


def test_sends_only_the_selected_text_and_message_id(agent_endpoint, monkeypatch):
    base, ca_bundle, requests = agent_endpoint
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:1")
    monkeypatch.setenv("NO_PROXY", "")
    message_id = uuid4()
    result = asyncio.run(CompatibleAgentRoute(f"{base}/message:send").send_message(
        "Check stock", message_id=message_id, bearer_token="example-token", ca_bundle=ca_bundle,
    ))
    assert requests == [
        ("/message:send", "1.0", "Bearer example-token",
         {"message": {"messageId": str(message_id), "role": "ROLE_USER", "parts": [{"text": "Check stock"}]}}),
    ]
    assert result.profile == "nexus-a2a-https/1"
    assert result.message_id == message_id
    assert result.response == {"task": {"id": "agent-task"}}


@pytest.mark.parametrize(("path", "code"), [
    ("redirect", "redirect_refused"),
    ("ambiguous", "response_rejected"),
    ("oversize", "response_too_large"),
])
def test_ambiguous_or_invalid_responses_never_trigger_a_second_send(agent_endpoint, path, code):
    base, ca_bundle, requests = agent_endpoint
    route = CompatibleAgentRoute(f"{base}/{path}/message:send")
    message_id = uuid4()
    with pytest.raises(CompatibleRouteError) as error:
        asyncio.run(route.send_message("One request", message_id=message_id, ca_bundle=ca_bundle))
    assert error.value.code == code
    assert error.value.message_id == message_id
    assert error.value.outcome_unknown
    [request] = requests
    assert request[0] == f"/{path}/message:send"


def test_rejects_untrusted_tls_before_sending_a_body(agent_endpoint):
    base, _, requests = agent_endpoint
    route = CompatibleAgentRoute(f"{base}/message:send")
    with pytest.raises(CompatibleRouteError):
        asyncio.run(route.send_message("One request", message_id=uuid4()))
    assert requests == []


def test_trusted_certificate_still_requires_the_expected_hostname(agent_endpoint):
    base, ca_bundle, requests = agent_endpoint
    endpoint = base.replace("localhost", "127.0.0.1") + "/message:send"
    with pytest.raises(CompatibleRouteError):
        asyncio.run(CompatibleAgentRoute(endpoint).send_message(
            "One request", message_id=uuid4(), ca_bundle=ca_bundle,
        ))
    assert requests == []


def test_agent_route_check_refuses_send_before_tls_or_credentials(monkeypatch):
    route = CompatibleAgentRoute("https://peer.example/message:send")
    message_id = uuid4()

    def unexpected_tls(**_):
        pytest.fail("An incompatible card must stop the send before TLS")

    monkeypatch.setattr(ssl, "create_default_context", unexpected_tls)
    with pytest.raises(CompatibleRouteError) as error:
        asyncio.run(route.send_message(
            "Synthetic task",
            message_id=message_id,
            bearer_token="unused-token",
            agent_card=agent_card("https://different.example"),
        ))
    assert error.value.code == "interface_mismatch"
    assert error.value.message_id == message_id
    assert not error.value.outcome_unknown


def test_official_a2a_rest_binding_over_https(tls_material):
    pytest.importorskip("a2a")
    uvicorn = pytest.importorskip("uvicorn")
    from a2a.server.agent_execution import AgentExecutor
    from a2a.server.request_handlers import DefaultRequestHandler
    from a2a.server.routes import create_rest_routes
    from a2a.server.tasks import InMemoryTaskStore
    from a2a.types import AgentCapabilities, AgentCard, AgentInterface, Message, Part, Role
    from google.protobuf.json_format import MessageToJson
    from starlette.applications import Starlette

    received = []

    class Echo(AgentExecutor):
        async def execute(self, context, event_queue):
            received.append(context.message)
            await event_queue.enqueue_event(Message(
                message_id="official-sdk-reply", role=Role.ROLE_AGENT, parts=[Part(text="Received")],
            ))

        async def cancel(self, context, event_queue):
            raise NotImplementedError

    cert_path, key_path = tls_material
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        base_url = f"https://localhost:{listener.getsockname()[1]}"
        card = AgentCard(
            name="Interop test", description="Synthetic peer", version="1",
            supported_interfaces=[AgentInterface(
                url=f"{base_url}/rest", protocol_binding="HTTP+JSON", protocol_version="1.0",
            )],
            capabilities=AgentCapabilities(),
            default_input_modes=["text/plain"], default_output_modes=["text/plain"],
        )
        handler = DefaultRequestHandler(agent_executor=Echo(), task_store=InMemoryTaskStore(), agent_card=card)
        app = Starlette(routes=create_rest_routes(request_handler=handler, path_prefix="/rest"))
        server = uvicorn.Server(uvicorn.Config(
            app, ssl_certfile=str(cert_path), ssl_keyfile=str(key_path),
            log_level="error", access_log=False, lifespan="off",
        ))
        worker = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        worker.start()
        try:
            deadline = time.monotonic() + 5
            while not server.started and worker.is_alive() and time.monotonic() < deadline:
                time.sleep(0.01)
            assert server.started
            message_id = uuid4()
            result = asyncio.run(CompatibleAgentRoute(f"{base_url}/rest/message:send").send_message(
                "Synthetic task", message_id=message_id, ca_bundle=cert_path,
                agent_card=MessageToJson(card).encode(),
            ))
        finally:
            server.should_exit = True
            worker.join(timeout=5)
        assert not worker.is_alive()
    assert len(received) == 1
    assert received[0].message_id == str(message_id)
    assert received[0].parts[0].text == "Synthetic task"
    assert result.response["message"]["messageId"] == "official-sdk-reply"


@pytest.mark.parametrize("endpoint", [
    "http://localhost/message:send",
    "https://user@localhost/message:send",
    "https://localhost/message:send?",
    "https://localhost/message:send#",
    "https://localhost/tasks",
])
def test_requires_an_explicit_https_operation(endpoint):
    with pytest.raises(ValueError):
        CompatibleAgentRoute(endpoint)
