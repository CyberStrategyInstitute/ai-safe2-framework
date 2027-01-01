"""Explicit A2A 1.0 HTTP+JSON transport for peers with server-authenticated TLS."""

from __future__ import annotations

import asyncio
import json
import math
import re
import ssl
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlsplit
from uuid import UUID

if TYPE_CHECKING:
    import httpx

COMPATIBLE_A2A_PROFILE = "nexus-a2a-https/1"
_A2A_VERSION = "1.0"
_MEDIA_TYPES = {"application/json", "application/a2a+json"}
_MAX_REQUEST_BYTES = 64 * 1024
_MAX_RESPONSE_BYTES = 1024 * 1024
_MAX_AGENT_CARD_BYTES = 64 * 1024
_BEARER = re.compile(r"[A-Za-z0-9._~+/-]+=*")


class AgentRouteStatus(str, Enum):
    """Redacted outcomes from checking an Agent Card against a configured route."""

    COMPATIBLE = "compatible"
    INVALID_AGENT_CARD = "invalid_agent_card"
    INTERFACE_MISMATCH = "interface_mismatch"
    AMBIGUOUS_INTERFACE = "ambiguous_interface"
    TENANT_REQUIRED = "tenant_required"
    REQUIRED_EXTENSION_UNSUPPORTED = "required_extension_unsupported"
    TEXT_INPUT_NOT_ADVERTISED = "text_input_not_advertised"


def _unique_card_members(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate Agent Card member")
        result[key] = value
    return result


def _reject_json_constant(_: str) -> None:
    raise ValueError("Non-JSON number in Agent Card")


class CompatibleRouteError(RuntimeError):
    """A stable error with local delivery knowledge and the caller's message ID."""

    def __init__(self, code: str, message_id: UUID, *, outcome_unknown: bool):
        super().__init__(code)
        self.code = code
        self.message_id = message_id
        self.outcome_unknown = outcome_unknown


@dataclass(frozen=True)
class CompatibleDelivery:
    """Correlate the peer's reply with the local request."""

    message_id: UUID
    response: dict
    profile: str = COMPATIBLE_A2A_PROFILE


@dataclass(frozen=True)
class CompatibleAgentRoute:
    """Send a text task to one operator-configured HTTPS operation."""

    endpoint: str
    timeout: float = 15.0

    def __post_init__(self) -> None:
        endpoint = urlsplit(self.endpoint)
        if (
            not self.endpoint.isascii()
            or any(ord(char) <= 32 or ord(char) == 127 for char in self.endpoint)
            or "\\" in self.endpoint
            or endpoint.scheme != "https"
            or not endpoint.hostname
            or endpoint.username is not None
            or endpoint.password is not None
            or "?" in self.endpoint
            or "#" in self.endpoint
            or not endpoint.path.endswith("/message:send")
        ):
            raise ValueError("Configure the exact HTTPS message:send operation")
        if endpoint.port is not None and not 1 <= endpoint.port <= 65535:
            raise ValueError("Invalid HTTPS endpoint port")
        if not math.isfinite(self.timeout) or not 0 < self.timeout <= 120:
            raise ValueError("Timeout must be greater than zero and at most 120 seconds")

    def check_agent_card(self, agent_card: bytes) -> AgentRouteStatus:
        """Check advertised text support offline for this operator-configured route."""
        if not isinstance(agent_card, bytes) or len(agent_card) > _MAX_AGENT_CARD_BYTES:
            return AgentRouteStatus.INVALID_AGENT_CARD
        try:
            card = json.loads(
                agent_card.decode("utf-8"),
                object_pairs_hook=_unique_card_members,
                parse_constant=_reject_json_constant,
            )
        except (ValueError, RecursionError):
            return AgentRouteStatus.INVALID_AGENT_CARD
        if not isinstance(card, dict):
            return AgentRouteStatus.INVALID_AGENT_CARD

        interfaces = card.get("supportedInterfaces")
        capabilities = card.get("capabilities")
        input_modes = card.get("defaultInputModes")
        if (
            not isinstance(interfaces, list)
            or not isinstance(capabilities, dict)
            or not isinstance(input_modes, list)
            or not all(isinstance(mode, str) for mode in input_modes)
        ):
            return AgentRouteStatus.INVALID_AGENT_CARD

        base = self.endpoint.removesuffix("/message:send")
        matching_tenants = []
        for interface in interfaces:
            if not isinstance(interface, dict):
                return AgentRouteStatus.INVALID_AGENT_CARD
            url = interface.get("url")
            binding = interface.get("protocolBinding")
            version = interface.get("protocolVersion")
            tenant = interface.get("tenant", "")
            if not all(isinstance(value, str) for value in (url, binding, version, tenant)):
                return AgentRouteStatus.INVALID_AGENT_CARD
            if url in (base, base + "/") and binding == "HTTP+JSON" and version == _A2A_VERSION:
                matching_tenants.append(tenant)
        if not matching_tenants:
            return AgentRouteStatus.INTERFACE_MISMATCH
        if len(matching_tenants) > 1:
            return AgentRouteStatus.AMBIGUOUS_INTERFACE
        if matching_tenants[0]:
            return AgentRouteStatus.TENANT_REQUIRED

        extensions = capabilities.get("extensions", [])
        if not isinstance(extensions, list):
            return AgentRouteStatus.INVALID_AGENT_CARD
        required_extension = False
        for extension in extensions:
            if not isinstance(extension, dict):
                return AgentRouteStatus.INVALID_AGENT_CARD
            uri = extension.get("uri")
            required = extension.get("required", False)
            if not isinstance(uri, str) or not uri or not isinstance(required, bool):
                return AgentRouteStatus.INVALID_AGENT_CARD
            required_extension |= required
        if required_extension:
            return AgentRouteStatus.REQUIRED_EXTENSION_UNSUPPORTED
        if "text/plain" not in input_modes:
            return AgentRouteStatus.TEXT_INPUT_NOT_ADVERTISED
        return AgentRouteStatus.COMPATIBLE

    async def send_message(
        self,
        text: str,
        *,
        message_id: UUID,
        bearer_token: str | None = None,
        ca_bundle: Path | None = None,
        agent_card: bytes | None = None,
    ) -> CompatibleDelivery:
        """Send one explicit text message and report a peer reply or unknown outcome."""
        if not isinstance(message_id, UUID):
            raise TypeError("message_id must be a UUID")
        if agent_card is not None:
            status = self.check_agent_card(agent_card)
            if status is not AgentRouteStatus.COMPATIBLE:
                raise CompatibleRouteError(status.value, message_id, outcome_unknown=False)
        if not isinstance(text, str) or not text.strip() or len(text) > _MAX_REQUEST_BYTES:
            raise CompatibleRouteError("invalid_text", message_id, outcome_unknown=False)
        try:
            body = json.dumps({
                "message": {"messageId": str(message_id), "role": "ROLE_USER", "parts": [{"text": text}]},
            }, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        except UnicodeError:
            raise CompatibleRouteError("invalid_text", message_id, outcome_unknown=False) from None
        if len(body) > _MAX_REQUEST_BYTES:
            raise CompatibleRouteError("request_too_large", message_id, outcome_unknown=False)
        try:
            tls_context = ssl.create_default_context(cafile=ca_bundle)
        except (OSError, TypeError, ValueError):
            raise CompatibleRouteError("invalid_ca_bundle", message_id, outcome_unknown=False) from None
        tls_context.minimum_version = max(tls_context.minimum_version, ssl.TLSVersion.TLSv1_2)
        tls_context.verify_mode = ssl.CERT_REQUIRED
        tls_context.check_hostname = True
        headers = {
            "A2A-Version": _A2A_VERSION,
            "Accept": "application/a2a+json, application/json",
            "Accept-Encoding": "identity",
            "Content-Type": "application/a2a+json",
        }
        if bearer_token is not None:
            if not isinstance(bearer_token, str) or len(bearer_token) > 8192 or not _BEARER.fullmatch(bearer_token):
                raise CompatibleRouteError("invalid_bearer_token", message_id, outcome_unknown=False)
            headers["Authorization"] = f"Bearer {bearer_token}"
        try:
            import httpx
        except ImportError:
            raise CompatibleRouteError("compatible_transport_unavailable", message_id, outcome_unknown=False) from None

        async with httpx.AsyncClient(
            verify=tls_context,
            follow_redirects=False,
            trust_env=False,
            timeout=self.timeout,
        ) as client:
            try:
                return await asyncio.wait_for(
                    self._exchange(client, message_id, headers, body), timeout=self.timeout,
                )
            except (httpx.HTTPError, asyncio.TimeoutError):
                raise CompatibleRouteError("outcome_unknown", message_id, outcome_unknown=True) from None

    async def _exchange(
        self, client: httpx.AsyncClient, message_id: UUID, headers: dict[str, str], body: bytes,
    ) -> CompatibleDelivery:
        async with client.stream("POST", self.endpoint, headers=headers, content=body) as response:
            if response.is_redirect:
                raise CompatibleRouteError("redirect_refused", message_id, outcome_unknown=True)
            response.raise_for_status()
            media = response.headers.get("content-type", "").partition(";")[0].strip().lower()
            encoding = response.headers.get("content-encoding", "identity").lower()
            if media not in _MEDIA_TYPES or encoding != "identity":
                raise CompatibleRouteError("response_rejected", message_id, outcome_unknown=True)
            data = bytearray()
            async for chunk in response.aiter_raw(chunk_size=65536):
                if len(data) + len(chunk) > _MAX_RESPONSE_BYTES:
                    raise CompatibleRouteError("response_too_large", message_id, outcome_unknown=True)
                data.extend(chunk)
        try:
            reply = json.loads(data)
        except (ValueError, RecursionError):
            raise CompatibleRouteError("response_rejected", message_id, outcome_unknown=True) from None
        if not isinstance(reply, dict) or ("task" in reply) == ("message" in reply):
            raise CompatibleRouteError("response_rejected", message_id, outcome_unknown=True)
        entry, field = (reply["task"], "id") if "task" in reply else (reply["message"], "messageId")
        if not isinstance(entry, dict) or not isinstance(entry.get(field), str) or not entry[field]:
            raise CompatibleRouteError("response_rejected", message_id, outcome_unknown=True)
        return CompatibleDelivery(message_id, reply)
