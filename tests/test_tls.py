"""Exercise the external monitor without depending on Azure or the host's OpenSSL version."""

import argparse
import json
import subprocess
from unittest.mock import Mock

import pytest

from scripts import check_tls

ORIGIN = "https://example.azurewebsites.net"
SUMMARY = "Protocol version: TLSv1.3\nCiphersuite: TLS_AES_256_GCM_SHA384\nVerification: OK\n"
HYBRID = SUMMARY + "Negotiated TLS1.3 group: X25519MLKEM768\n"
REJECTED = subprocess.CompletedProcess("openssl", 1, stderr="tlsv1 alert protocol version:SSL alert number 70\n")


@pytest.mark.parametrize(
    "origin",
    [
        "http://example.azurewebsites.net",
        ORIGIN + "/mcp",
        ORIGIN + ".invalid",
        ORIGIN + "?token=private",
        "https://u@example.azurewebsites.net",
        "https://localhost",
    ],
)
def test_invalid_origin(origin: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        check_tls.hosts(origin)


@pytest.mark.parametrize(
    ("text", "status"),
    [
        (HYBRID, "hybrid"),
        (SUMMARY + "Negotiated TLS1.3 group: SecP384r1MLKEM1024", "hybrid"),
        (SUMMARY + "Peer Temp Key: ECDH, secp384r1, 384 bits", "classical"),
        (SUMMARY + "Server Temp Key: X25519, 253 bits", "classical"),
        (SUMMARY + "Negotiated TLS1.3 group: UnknownMLKEM768", "unknown"),
        (SUMMARY, "error"),
        (HYBRID.replace("OK", "failed"), "error"),
        (HYBRID.replace("TLSv1.3", "TLSv1.2"), "error"),
    ],
)
def test_classification(text: str, status: str) -> None:
    assert check_tls.parse_handshake(text)["status"] == status


@pytest.mark.parametrize(
    ("first", "status"),
    [
        (Mock(returncode=0, stderr=HYBRID), "hybrid"),
        (Mock(returncode=0, stderr=SUMMARY + "Peer Temp Key: X25519, 253 bits", stdout=HYBRID), "classical"),
        (Mock(returncode=1, stderr=HYBRID + "private"), "error"),
        (subprocess.TimeoutExpired("openssl", 15), "error"),
    ],
)
def test_monitor(
    first: object, status: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Always sample both hosts, even if the first handshake fails."""
    checks = [Mock(stdout="OpenSSL 3.5.10"), first]
    if status != "error":
        checks.append(REJECTED)
    run = Mock(side_effect=[*checks, Mock(returncode=0, stderr=HYBRID), REJECTED])
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr("sys.argv", ["check_tls.py", ORIGIN])
    assert check_tls.main() == (0 if status == "hybrid" else 1)
    output = capsys.readouterr().out
    assert "private" not in output
    app, scm = [json.loads(row) for row in output.splitlines()]
    assert (app["status"], scm["status"]) == (status, "hybrid")
    assert scm["group"] == "X25519MLKEM768"
    assert scm["tls12"] == "rejected"
    assert [app["host"], scm["host"]] == ["example.azurewebsites.net", "example.scm.azurewebsites.net"]
    expected_hosts = [app["host"]] * (1 if status == "error" else 2) + [scm["host"]] * 2
    for call, host in zip(run.call_args_list[1:], expected_hosts, strict=True):
        command = call.args[0]
        assert command[command.index("-connect") + 1] == f"{host}:443"
        assert command[command.index("-servername") + 1] == command[command.index("-verify_hostname") + 1] == host
        assert "-verify_return_error" in command and "-groups" not in command
        assert call.kwargs["stdin"] == call.kwargs["stdout"] == subprocess.DEVNULL
        assert call.kwargs["timeout"] > 0
    assert "-tls1_3" in run.call_args_list[-2].args[0]
    assert "-tls1_2" in run.call_args_list[-1].args[0]


@pytest.mark.parametrize(
    ("legacy", "expected"),
    [
        (Mock(returncode=0, stderr="Protocol version: TLSv1.2"), "accepted"),
        (Mock(returncode=1, stderr="connect failed"), "inconclusive"),
        (subprocess.TimeoutExpired("openssl", 15), "inconclusive"),
    ],
)
def test_tls12_does_not_pass_on_success_or_network_error(
    legacy: object, expected: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    modern = Mock(returncode=0, stderr=HYBRID)
    run = Mock(side_effect=[Mock(stdout="OpenSSL 4.1.1"), modern, REJECTED, modern, legacy])
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr("sys.argv", ["check_tls.py", ORIGIN])
    assert check_tls.main() == 1
    app, scm = [json.loads(row) for row in capsys.readouterr().out.splitlines()]
    assert app["tls12"] == "rejected" and scm["tls12"] == expected


@pytest.mark.parametrize("version", ["LibreSSL 3.3.6", "OpenSSL 3.4.0"])
def test_unsupported_client(monkeypatch: pytest.MonkeyPatch, version: str) -> None:
    run = Mock(return_value=Mock(stdout=version))
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr("sys.argv", ["check_tls.py", ORIGIN])
    with pytest.raises(SystemExit) as exc:
        check_tls.main()
    assert exc.value.code == 2
    run.assert_called_once()
