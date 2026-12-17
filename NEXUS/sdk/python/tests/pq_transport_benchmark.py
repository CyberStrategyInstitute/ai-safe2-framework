"""Opt-in measurements over synthetic credentials and Windows/Linux loopback."""

import asyncio
import hashlib
import json
import math
import os
import platform
import ssl
import subprocess
import time
from collections import Counter
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from uuid import uuid4

from nexus_sdk.pq_channel import PQ_PROFILE, PostQuantumAgentChannel, ProtectedChannelError

HANDLER_DELAY_SECONDS = 0.025
_SAMPLE_INTERVAL_SECONDS = 0.05
_RECIPIENT = "did:nexus:receiver"


def _latency(values):
    if not values:
        return None
    ordered = sorted(values)
    return {
        "p50_ms": round(ordered[math.ceil(0.50 * len(ordered)) - 1] * 1000, 2),
        "p95_ms": round(ordered[math.ceil(0.95 * len(ordered)) - 1] * 1000, 2),
    }


def measure_handshakes(group, root, sender, receiver):
    """Count TLS record bytes with neither TCP nor application I/O."""
    client = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    for context, credentials in ((client, sender), (server, receiver)):
        context.minimum_version = context.maximum_version = ssl.TLSVersion.TLSv1_3
        context.set_groups(group)
        context.set_alpn_protocols(["http/1.1"])
        context.load_cert_chain(*credentials)
        context.load_verify_locations(cafile=root)
    server.verify_mode = ssl.CERT_REQUIRED
    server.num_tickets = 0
    sender_der = ssl.PEM_cert_to_DER_cert(sender[0].read_text(encoding="ascii"))
    receiver_der = ssl.PEM_cert_to_DER_cert(receiver[0].read_text(encoding="ascii"))

    def run():
        client_in, client_out, server_in, server_out = (ssl.MemoryBIO() for _ in range(4))
        sides = (
            (
                client.wrap_bio(client_in, client_out, server_hostname="localhost"),
                client_out,
                server_in,
            ),
            (server.wrap_bio(server_in, server_out, server_side=True), server_out, client_in),
        )
        elapsed = time.perf_counter()
        sizes = [0, 0]
        done = [False, False]
        for _ in range(16):
            for index, (engine, outgoing, incoming) in enumerate(sides):
                if not done[index]:
                    try:
                        engine.do_handshake()
                    except (ssl.SSLWantReadError, ssl.SSLWantWriteError):
                        pass
                    else:
                        done[index] = True
                data = outgoing.read()
                sizes[index] += len(data)
                incoming.write(data)
            if all(done):
                break
        elapsed = time.perf_counter() - elapsed
        assert all(done), "the in-memory TLS pair did not finish its handshake"
        for index, expected in enumerate((receiver_der, sender_der)):
            engine = sides[index][0]
            assert engine.getpeercert(binary_form=True) == expected
            assert engine.version() == "TLSv1.3"
            assert engine.selected_alpn_protocol() == "http/1.1"
            assert not engine.session_reused
            if hasattr(engine, "group"):
                assert engine.group().casefold() == group.casefold()
        chains = [[len(cert) for cert in engine.get_unverified_chain()] for engine, _, _ in sides]
        return sizes, elapsed, chains

    for _ in range(3):
        run()
    rows = [run() for _ in range(30)]
    return {
        "group": group,
        "samples": len(rows),
        "sender_leaf_der_bytes": len(sender_der),
        "receiver_leaf_der_bytes": len(receiver_der),
        "transmitted_sender_chain_der_bytes": rows[0][2][1],
        "transmitted_receiver_chain_der_bytes": rows[0][2][0],
        "client_to_server_bytes_min_max": [
            min(row[0][0] for row in rows),
            max(row[0][0] for row in rows),
        ],
        "server_to_client_bytes_min_max": [
            min(row[0][1] for row in rows),
            max(row[0][1] for row in rows),
        ],
        "total_tls_bytes_min_max": [
            min(sum(row[0]) for row in rows),
            max(sum(row[0]) for row in rows),
        ],
        **_latency([row[1] for row in rows]),
    }


def _make_channel(tmp_path, transport, label, address, recipient_uri, root, did, uri, chain, key):
    config = tmp_path / f"{label}-sender.json"
    config.write_text(
        json.dumps(
            {
                "profile": PQ_PROFILE,
                "local_did": did,
                "local_uri": uri,
                "certificate_chain": str(chain),
                "private_key": str(key),
                "state_db": str(tmp_path / f"{label}-sender.sqlite3"),
            }
        ),
        encoding="utf-8",
    )
    enrollment = tmp_path / f"{label}-sender-enrollment.json"
    enrollment.write_text(
        json.dumps(
            {
                "revision": 1,
                "valid_until_unix": int(time.time()) + 240,
                "peers": [
                    {
                        "name": "receiver",
                        "agent_did": _RECIPIENT,
                        "workload_uri": recipient_uri,
                        "endpoint": f"https://{address}/message:send",
                        "trust_bundle": str(root),
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    subprocess.run([transport, "init-sender", config], check=True, capture_output=True, timeout=8)
    subprocess.run(
        [transport, "publish-sender", config, enrollment],
        check=True,
        capture_output=True,
        timeout=8,
    )
    return PostQuantumAgentChannel(transport, sender_config=config, timeout=15)


@asynccontextmanager
async def _counted_relay(destination, *, forward_bytes, delay):
    """Forward TLS ciphertext without terminating it and count only stream bytes."""
    results = asyncio.Queue()
    tasks = set()

    async def pipe(source, target):
        size = 0
        while data := await source.read(forward_bytes):
            size += len(data)
            target.write(data)
            await target.drain()
            if delay:
                await asyncio.sleep(delay)
        if target.can_write_eof():
            target.write_eof()
        return size

    async def exchange(reader, writer):
        upstream_writer = None
        try:
            host, port = destination.split(":")
            upstream, upstream_writer = await asyncio.open_connection(host, int(port))
            pair = (
                asyncio.create_task(pipe(reader, upstream_writer)),
                asyncio.create_task(pipe(upstream, writer)),
            )
            try:
                counts = await asyncio.gather(*pair)
            finally:
                for task in pair:
                    task.cancel()
                await asyncio.gather(*pair, return_exceptions=True)
            results.put_nowait(counts)
        except OSError as error:
            results.put_nowait(error)
        finally:
            for stream in (writer, upstream_writer):
                if stream is not None:
                    stream.close()
                    with suppress(ConnectionError):
                        await stream.wait_closed()

    def accept(reader, writer):
        task = asyncio.create_task(exchange(reader, writer))
        tasks.add(task)
        task.add_done_callback(tasks.discard)

    async with await asyncio.start_server(accept, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        try:
            yield f"127.0.0.1:{port}", results
        finally:
            for task in tasks.copy():
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)


async def measure_deliveries(
    *, tmp_path, transport, address, recipient_uri, root, senders, sink, process, psutil
):
    channels = [
        _make_channel(tmp_path, transport, f"direct-{slot}", address, recipient_uri, root, *sender)
        for slot, sender in enumerate(senders)
    ]
    recorded = set()

    def envelope(did, message_id, text):
        return {
            "sender": {"agent_did": did},
            "recipient": {"agent_did": _RECIPIENT},
            "message_id": message_id,
            "content": {"goal": text},
        }

    async def deliver(channel, did, text):
        message_id = str(uuid4())
        content_hash = hashlib.sha256(text.encode()).hexdigest()
        start = time.perf_counter()
        try:
            response = await channel.send_task(envelope(did, message_id, text), "receiver")
        except ProtectedChannelError as error:
            return (did, message_id, content_hash), time.perf_counter() - start, error.code
        elapsed = time.perf_counter() - start
        assert response["message"]["messageId"] == message_id
        assert response["message"]["parts"] == [{"text": content_hash}]
        return (did, message_id, content_hash), elapsed, "reply"

    def read_sink():
        rows = [tuple(json.loads(call.read_bytes())) for call in sink.glob("*.json")]
        assert len(rows) == len(set(rows)), "a handler ran more than once"
        return set(rows)

    async def sample(stop, peaks):
        while not stop.is_set():
            parent = process.memory_info().rss
            children = 0
            for child in process.children():
                with suppress(psutil.NoSuchProcess):
                    children += child.memory_info().rss
            peaks[0] = max(peaks[0], parent)
            peaks[1] = max(peaks[1], parent + children)
            await asyncio.sleep(_SAMPLE_INTERVAL_SECONDS)

    async def scenario(size, concurrency, waves, active_senders):
        text = "x" * size
        stop = asyncio.Event()
        peaks = [process.memory_info().rss] * 2
        task = asyncio.create_task(sample(stop, peaks))
        cpu_start = sum(process.cpu_times()[:2])
        start = time.perf_counter()
        rows = []
        try:
            for _ in range(waves):
                slots = [i % active_senders for i in range(concurrency)]
                rows.extend(
                    await asyncio.gather(
                        *(deliver(channels[i], senders[i][0], text) for i in slots)
                    )
                )
        finally:
            stop.set()
            await task

        wall = time.perf_counter() - start
        cpu_seconds = sum(process.cpu_times()[:2]) - cpu_start
        observed = read_sink()
        new_calls = observed - recorded
        recorded.update(observed)
        expected = {row[0] for row in rows}
        replies = {row[0] for row in rows if row[2] == "reply"}
        assert replies <= new_calls <= expected
        errors = Counter(row[2] for row in rows if row[2] != "reply")
        refused = {row[0] for row in rows if row[2] == "sender_concurrency_exhausted"}
        assert not new_calls & refused, "a refused request reached the handler"
        return {
            "goal_bytes": size,
            "offered_concurrency": concurrency,
            "senders": active_senders,
            "attempted": len(rows),
            "replies": len(replies),
            "handler_calls": len(new_calls),
            "errors": dict(errors),
            "successful_latency": _latency([row[1] for row in rows if row[2] == "reply"]),
            "wall_seconds_including_sampling_tail": round(wall, 3),
            "receiver_native_cpu_seconds": round(cpu_seconds, 4),
            "receiver_native_sampled_peak_rss_bytes": peaks[0],
            "receiver_and_live_children_sampled_peak_rss_bytes": peaks[1],
        }

    for i in range(4):
        slot = i % len(senders)
        assert (await deliver(channels[slot], senders[slot][0], "warmup"))[2] == "reply"
    recorded.update(read_sink())

    scenarios = [
        await scenario(size, concurrency, waves, count)
        for size, concurrency, waves, count in (
            (4096, 1, 20, 1),
            (4096, 4, 6, 1),
            (4096, 8, 4, 1),
            (4096, 8, 4, 2),
            (4096, 16, 2, 2),
            (262144, 1, 8, 1),
        )
    ]
    assert all(
        row["replies"] == row["attempted"] for row in scenarios if row["offered_concurrency"] == 1
    )

    did = senders[0][0]
    empty = channels[0]._prepare(envelope(did, str(uuid4()), ""), "receiver")["body"]
    body_limit = 1024 * 1024
    limit_goal_bytes = body_limit - len(json.dumps(empty, separators=(",", ":")).encode())
    admitted, _, at_limit = await deliver(channels[0], did, "x" * limit_goal_bytes)
    denied, _, over_limit = await deliver(channels[0], did, "x" * (limit_goal_bytes + 1))
    assert at_limit == "reply" and over_limit == "message_too_large"
    observed = read_sink()
    assert admitted in observed and denied not in observed

    frame_sizes = []
    for size, forward_bytes, delay in ((4096, 16384, 0), (262144, 16384, 0), (4096, 512, 0.001)):
        async with _counted_relay(address, forward_bytes=forward_bytes, delay=delay) as (
            relay_address,
            counted,
        ):
            relay = _make_channel(
                tmp_path,
                transport,
                f"relay-{size}-{forward_bytes}",
                relay_address,
                recipient_uri,
                root,
                *senders[0],
            )
            received, elapsed, status = await deliver(relay, did, "x" * size)
            assert status == "reply" and received in read_sink()
            counts = await asyncio.wait_for(counted.get(), timeout=5)
            if isinstance(counts, OSError):
                raise counts
            frame_sizes.append(
                {
                    "goal_bytes": size,
                    "relay_forward_chunk_max_bytes": forward_bytes,
                    "relay_sleep_after_chunk_ms": delay * 1000,
                    "elapsed_ms": round(elapsed * 1000, 2),
                    "client_to_server_tls_bytes": counts[0],
                    "server_to_client_tls_bytes": counts[1],
                }
            )

    return {
        "method": "SDK native sender and receiver on loopback with live sender enrollment",
        "handler_fixed_delay_ms": HANDLER_DELAY_SECONDS * 1000,
        "rss_sample_interval_ms": _SAMPLE_INTERVAL_SECONDS * 1000,
        "host": {
            "os": platform.system(),
            "os_release": platform.release(),
            "arch": platform.machine(),
            "logical_cpus": os.cpu_count(),
            "python": platform.python_version(),
            "python_tls": ssl.OPENSSL_VERSION,
        },
        "native_binary_sha256": hashlib.sha256(Path(transport).read_bytes()).hexdigest(),
        "loads": scenarios,
        "body_limit": {
            "accepted_bytes": body_limit,
            "refused_bytes": body_limit + 1,
            "refusal_code": over_limit,
        },
        "ciphertext_stream_samples": frame_sizes,
    }
