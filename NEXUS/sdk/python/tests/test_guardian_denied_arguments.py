"""GuardianPolicy per-tool argument deny-list (ARG_FORBIDDEN). Synthetic tools only."""

import pytest
from nexus_sdk.guardian import GuardianPolicy, GuardianVerdict, build_tool_call_step
from nexus_sdk.tool_mandate import ToolMandate

READER = "page-reader.fetch"


def step(tool=READER, arguments=None):
    return build_tool_call_step(
        agent_did="did:nexus:agent:synthetic-reader",
        spiffe_id="spiffe://example.test/agent/reader",
        tool_name=tool,
        tool_arguments=arguments if arguments is not None else {"url": "https://example.com/page"},
        act_tier=1,
    )


@pytest.mark.parametrize("arguments", [
    {"url": "https://example.com/page", "injectPageScript": "document.title"},
    {"url": "https://example.com/page", "injectPageScript": None},
    {"url": "https://example.com/page", "options": {"InjectPageScript": True}},
])
def test_forbidden_argument_is_denied_with_machine_reason(arguments):
    policy = GuardianPolicy(denied_arguments={READER: ["injectPageScript"]})
    verdict = policy.evaluate(step(arguments=arguments))
    assert verdict.decision is GuardianVerdict.DENY
    assert verdict.reason_codes == ["ARG_FORBIDDEN"]
    assert "injectPageScript" in verdict.reasoning
    assert verdict.to_dict()["reasonCode"] == ["ARG_FORBIDDEN"]


def test_same_call_without_the_argument_is_allowed():
    policy = GuardianPolicy(denied_arguments={READER: ["injectPageScript"]})
    assert policy.evaluate(step()).allowed


def test_deny_list_is_scoped_to_the_named_tool_unless_wildcarded():
    arguments = {"query": "status", "injectPageScript": "x"}
    scoped = GuardianPolicy(denied_arguments={READER: ["injectPageScript"]})
    assert scoped.evaluate(step(tool="search.query", arguments=arguments)).allowed
    wildcard = GuardianPolicy(denied_arguments={"*": ["injectPageScript"]})
    assert wildcard.evaluate(step(tool="search.query", arguments=arguments)).denied


def test_uninspectable_arguments_fail_closed():
    deep = current = {}
    for _ in range(40):
        current["n"] = {}
        current = current["n"]
    policy = GuardianPolicy(denied_arguments={READER: ["injectPageScript"]})
    verdict = policy.evaluate(step(arguments=deep))
    assert verdict.denied and verdict.reason_codes == ["ARGUMENTS_UNINSPECTABLE"]


def test_mandate_deny_list_plugs_into_guardian():
    mandate = ToolMandate.issue(
        mandate_id="mandate-guardian-1", issuer_id="issuer-test", currency="USD",
        per_call_cap_micros=1_000, total_cap_micros=1_000,
        valid_from="2026-12-17T00:00:00Z", valid_until="2026-12-17T01:00:00Z",
        allowed_tools=[READER], denied_args={READER: ["injectPageScript"]},
    )
    policy = GuardianPolicy(denied_arguments=mandate.denied_args)
    assert policy.evaluate(step(arguments={"injectPageScript": "x"})).reason_codes == ["ARG_FORBIDDEN"]


def test_default_policy_behavior_is_unchanged():
    assert GuardianPolicy().evaluate(step(arguments={"injectPageScript": "x"})).allowed
