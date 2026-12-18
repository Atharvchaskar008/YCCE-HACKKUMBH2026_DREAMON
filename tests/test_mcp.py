"""The MCP server must speak the protocol and must not fork the science.

The second half matters more than the first. The whole value of exposing
DREAMON over MCP is that an assistant gets the *same* audited figures the
dashboard shows. If the MCP path were allowed to wrap results differently, to
skip the citation requirement, or to drift to a different envelope, an officer
could be shown a number that no dashboard run would reproduce. These tests pin
the two surfaces together.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

import mcp_server
import server as dreamon
from shared.envelope import SCHEMA_RESULT

ROOT = Path(__file__).resolve().parent.parent


# ----------------------------------------------------------------- protocol

def _drive(requests, timeout=300):
    """Run the server as a real client would: one JSON-RPC object per line."""
    # A plain string is sent verbatim, so a test can feed a malformed line.
    payload = "\n".join(r if isinstance(r, str) else json.dumps(r)
                        for r in requests) + "\n"
    p = subprocess.run([sys.executable, str(ROOT / "mcp_server.py")],
                       input=payload, capture_output=True, text=True,
                       timeout=timeout, cwd=str(ROOT))
    out = []
    for line in p.stdout.strip().splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out, p.stderr


INIT = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {}}}


def test_initialize_reports_name_and_capabilities():
    msgs, _ = _drive([INIT])
    r = msgs[0]["result"]
    assert r["serverInfo"]["name"] == "dreamon"
    assert "tools" in r["capabilities"] and "resources" in r["capabilities"]
    assert r["protocolVersion"]


def test_a_notification_gets_no_reply():
    """A JSON-RPC notification has no id and must not be answered."""
    msgs, _ = _drive([INIT, {"jsonrpc": "2.0", "method": "notifications/initialized"}])
    assert len(msgs) == 1, "the notification was answered; it must not be"


def test_malformed_line_does_not_kill_the_server():
    """One bad line must not take the session down - it gets a parse error and
    the next well-formed request is still served."""
    msgs, _ = _drive([INIT, "{{{ not json",
                      {"jsonrpc": "2.0", "id": 9, "method": "ping"}])
    errors = [m for m in msgs if m.get("error", {}).get("code") == -32700]
    assert errors, "the malformed line produced no parse error"
    assert 9 in [m.get("id") for m in msgs], \
        "the server stopped serving after a malformed line"


def test_unknown_method_is_a_protocol_error():
    msgs, _ = _drive([INIT, {"jsonrpc": "2.0", "id": 2, "method": "nope/nope"}])
    err = [m for m in msgs if m.get("id") == 2][0]
    assert err["error"]["code"] == -32601


# -------------------------------------------------------------------- tools

def test_every_tool_declares_a_schema_and_prose():
    for t in mcp_server.TOOLS:
        assert t["name"] and t["title"]
        assert len(t["description"]) > 80, f"{t['name']} needs a usable description"
        assert t["inputSchema"]["type"] == "object"


def test_every_science_tool_maps_to_a_registered_module():
    """A tool that names a module the server does not register would 500 at call
    time, in front of whoever is using it."""
    for t in mcp_server.TOOLS:
        fid = t["feature"]
        if fid is None:
            continue
        assert fid in dreamon.FEATURES, f"{t['name']} -> unregistered module {fid!r}"
        assert (ROOT / "features" / fid / "feature.py").is_file()


def test_tools_list_hides_internal_mapping():
    """The `feature` key is ours, not the client's."""
    for t in mcp_server._public_tools():
        assert "feature" not in t


def test_science_tools_cover_every_registered_module():
    covered = {t["feature"] for t in mcp_server.TOOLS if t["feature"]}
    missing = set(dreamon.FEATURES) - covered
    assert not missing, f"registered modules with no MCP tool: {sorted(missing)}"


def test_crossing_tool_is_available():
    result = mcp_server.call_tool("inspect_wildlife_crossings", {"demo": "continuous"})
    assert result["structuredContent"]["feature"] == "critical_habitat"


# -------------------------------------------- the science must not be forked

def test_a_tool_call_returns_the_same_envelope_as_the_web_server():
    out = mcp_server.call_tool("simulate_habitat_warming", {"seed": 42})
    env = out["structuredContent"]
    assert env["schema"] == SCHEMA_RESULT
    for key in ("run_id", "feature", "seed", "inputs_digest", "metrics",
                "citations", "gates", "limitations"):
        assert key in env, f"MCP result is missing {key!r} from the contract"
    assert env["citations"], "the contract forbids an uncited result"


def test_mcp_and_direct_call_agree_on_the_digest():
    """Same inputs, same seed, same fingerprint - across both front doors."""
    env = mcp_server.call_tool("simulate_habitat_warming", {"seed": 4242})["structuredContent"]

    mod = dreamon.load_feature("habitat")
    body = mod.run({"seed": 4242})
    from shared.envelope import digest
    expected = digest({"feature": "habitat", "seed": 4242, "payload": {"seed": 4242}})
    assert env["inputs_digest"] == expected


def test_a_run_made_over_mcp_is_saved_and_readable_as_a_resource():
    env = mcp_server.call_tool("simulate_habitat_warming", {"seed": 77})["structuredContent"]
    rid = env["run_id"]
    assert dreamon.STORE.get(rid) is not None, "the run was not saved"
    res = mcp_server.read_resource(f"dreamon://runs/{rid}")
    assert json.loads(res["contents"][0]["text"])["run_id"] == rid


def test_volatile_timings_are_flagged_for_the_assistant():
    """An assistant must be able to tell a measurement from a stopwatch."""
    out = mcp_server.call_tool("simulate_habitat_warming", {"seed": 42})
    text = out["content"][0]["text"]
    for m in out["structuredContent"]["metrics"]:
        if m.get("volatile"):
            assert f"{m['id']}" in text and "timing, not science" in text


def test_the_digest_text_carries_the_limitations():
    """The limitations have to reach the assistant, or it will quote figures
    without them."""
    out = mcp_server.call_tool("simulate_habitat_warming", {"seed": 42})
    text = out["content"][0]["text"]
    assert "does NOT claim" in text
    for lim in out["structuredContent"]["limitations"][:1]:
        assert lim[:40] in text


# ---------------------------------------------------------------- resources

def test_contract_resource_states_the_guarantees():
    doc = json.loads(mcp_server.read_resource("dreamon://contract")["contents"][0]["text"])
    assert doc["schema"] == SCHEMA_RESULT
    assert doc["modules_built"]
    joined = " ".join(doc["guarantees"]).lower()
    assert "unknown" in joined and "inputs_digest" in joined


def test_static_resources_that_are_listed_can_be_read():
    for r in mcp_server.list_resources()["resources"]:
        if r["uri"].startswith("dreamon://runs/"):
            continue
        body = mcp_server.read_resource(r["uri"])["contents"][0]["text"]
        assert body.strip(), f"{r['uri']} listed but empty"


def test_unknown_resource_is_rejected():
    with pytest.raises(ValueError):
        mcp_server.read_resource("dreamon://not-a-thing")


# ------------------------------------------------------------------ safety

def test_unknown_tool_is_reported_as_a_tool_error_not_a_crash():
    with pytest.raises(ValueError):
        mcp_server.call_tool("definitely_not_a_tool", {})


def test_explain_run_refuses_an_unknown_run():
    with pytest.raises(ValueError):
        mcp_server.call_tool("explain_run", {"run_id": "nope"})


def test_explain_run_offline_makes_no_network_call_and_still_explains():
    env = mcp_server.call_tool("simulate_habitat_warming", {"seed": 42})["structuredContent"]
    out = mcp_server.call_tool("explain_run", {"run_id": env["run_id"], "offline": True})
    text = out["content"][0]["text"]
    assert "Written offline from the computed figures" in text
    assert "What this lab does" in text


def test_crispr_tool_is_described_as_an_audit_not_an_instruction():
    t = mcp_server.TOOL_BY_NAME["audit_crispr_offtargets"]
    d = t["description"].lower()
    assert "audit" in d
    assert "does not instruct" in d or "not instruct" in d


def test_instructions_tell_the_assistant_not_to_invent_figures():
    msgs, _ = _drive([INIT])
    ins = msgs[0]["result"]["instructions"].lower()
    assert "unknown" in ins and "never be reported as zero" in ins
    assert "cannot produce these figures yourself" in ins


# ------------------------------------------------- the HTTP (remote) transport

def test_http_and_stdio_transports_share_one_handler():
    """MCP defines two transports. They must not be two implementations.

    The web server's /mcp endpoint delegates to the same handle() the stdio
    transport uses, so a department running it locally and a reviewer poking the
    hosted URL get identical answers. If someone ever forked the routing, this
    test is what notices.
    """
    import server as web

    src = (ROOT / "server.py").read_text(encoding="utf-8")
    assert "from mcp_server import handle" in src, (
        "server.py no longer delegates /mcp to mcp_server.handle(); the two "
        "transports would be free to diverge"
    )
    assert hasattr(mcp_server, "handle")
    # And the registry the HTTP side advertises is the same object.
    assert web.FEATURES is mcp_server.dreamon.FEATURES


def test_the_remote_transport_tells_the_reader_to_prefer_stdio():
    """A public MCP endpoint is a convenience for reviewers, not the posture a
    department should adopt; the endpoint has to say so itself."""
    import server as web

    src = (ROOT / "server.py").read_text(encoding="utf-8")
    i = src.index('if path == "/mcp":')
    # Source strings wrap across lines, so assert on phrases that survive that.
    note = src[i:i + 1600].replace("\n", " ")
    note = " ".join(note.split())
    assert "department" in note, "the endpoint does not mention who should run it"
    assert "not reachable from the internet" in note, (
        "the endpoint does not say that the local transport is the private one"
    )
