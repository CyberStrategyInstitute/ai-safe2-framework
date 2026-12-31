"""Wire-level cases for the bounded integer-only JSON profile."""

import pytest

from nexus_sdk.wire_json import WireJSONError, canonical_json, decode_wire_json


def test_decode_and_canonicalize_peer_bytes():
    raw = br'{"\ue000":1, "\ud83d\ude00":2, "data":[true,null,-3]}'
    expected = '{"data":[true,null,-3],"\U0001f600":2,"\ue000":1}'.encode("utf-8")
    assert canonical_json(decode_wire_json(raw)) == expected
    assert decode_wire_json(expected, require_canonical=True) == decode_wire_json(raw)


@pytest.mark.parametrize(
    "raw",
    [
        b'{"id":1,"id":2}',
        br'{"nested":[{"id":1,"\u0069d":2}]}',
        b'{"x":1.0}',
        b"1e3",
        b"NaN",
        b"Infinity",
        b"-9007199254740992",
        b"1" * 100,
        b'"\xff"',
        b"\xef\xbb\xbf{}",
        br'"\ud800"',
        b"{}{}",
        b"[" * 33 + b"0" + b"]" * 33,
        b"[" + b"0," * 10_000 + b"0]",
        b" " * 65_536 + b"{}",
    ],
)
def test_refuses_malformed_ambiguous_or_out_of_profile_json(raw):
    with pytest.raises(WireJSONError):
        decode_wire_json(raw)


@pytest.mark.parametrize("raw", [b" {}", b'{"z":0,"a":1}', b"-0", br'"\u0061"'])
def test_strict_mode_requires_exact_canonical_wire_bytes(raw):
    decode_wire_json(raw)
    with pytest.raises(WireJSONError, match="canonical"):
        decode_wire_json(raw, require_canonical=True)


def test_duplicate_error_contains_no_caller_field_value():
    with pytest.raises(WireJSONError) as caught:
        decode_wire_json(b'{"synthetic-private-name":1,"synthetic-private-name":2}')
    assert "synthetic-private-name" not in str(caught.value)
