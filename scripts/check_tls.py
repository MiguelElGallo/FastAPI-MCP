"""Check Stockroom's negotiated TLS 1.3 group and test that both hosts reject TLS 1.2."""

import argparse
import json
import re
import subprocess
from datetime import UTC, datetime

# Classify the negotiated group independently of the record cipher and certificate signature.
HYBRID = {"X25519MLKEM768", "SecP256r1MLKEM768", "SecP384r1MLKEM1024"}
CLASSICAL = {"X25519", "X448", "secp256r1", "prime256v1", "secp384r1", "secp521r1", "P-256", "P-384", "P-521"}


def hosts(origin: str) -> tuple[str, str]:
    """Derive SCM only for the public Azure hostname format provisioned by this template."""
    match = re.fullmatch(r"https://([a-z0-9][a-z0-9-]{0,61}[a-z0-9])\.azurewebsites\.net/?", origin.lower())
    if not match:
        raise argparse.ArgumentTypeError("Expected https://<site>.azurewebsites.net from FASTAPI_PUBLIC_URL.")
    site = match[1]
    return f"{site}.azurewebsites.net", f"{site}.scm.azurewebsites.net"


def parse_handshake(summary: str) -> dict[str, str]:
    """Read only the verified handshake summary. Never log raw OpenSSL diagnostics."""
    fields = dict(line.split(": ", 1) for line in summary.splitlines() if ": " in line)
    if fields.get("Verification") != "OK" or fields.get("Protocol version") != "TLSv1.3":
        return {"status": "error", "reason": "unverified or unexpected TLS version"}

    group = fields.get("Negotiated TLS1.3 group")
    if not group:
        # OpenSSL can report a classical exchange as 'ECDH, secp384r1, 384 bits'.
        key = fields.get("Peer Temp Key") or fields.get("Server Temp Key", "")
        group = key.removeprefix("ECDH, ").split(",")[0]
    if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", group):
        return {"status": "error", "reason": "missing or unreadable negotiated group"}
    status = "unknown"
    if group in HYBRID:
        status = "hybrid"
    elif group in CLASSICAL:
        status = "classical"
    return {"status": status, "protocol": "TLSv1.3", "group": group, "cipher": fields.get("Ciphersuite", "unknown")}


def handshake(host: str, version: str) -> subprocess.CompletedProcess[str]:
    # Leave group selection to the local OpenSSL policy so classical fallback remains visible.
    command = [
        "openssl",
        "s_client",
        "-brief",
        version,
        "-connect",
        f"{host}:443",
        "-servername",
        host,
        "-verify_hostname",
        host,
        "-verify_return_error",
    ]
    # s_client writes its diagnostics to stderr. Discard any application bytes on stdout.
    return subprocess.run(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        errors="replace",
        timeout=15,
    )


def probe(host: str) -> dict[str, str]:
    try:
        result = handshake(host, "-tls1_3")
    except subprocess.TimeoutExpired:
        return {"status": "error", "reason": "handshake timeout"}
    except OSError:
        return {"status": "error", "reason": "cannot run openssl"}
    if result.returncode:
        return {"status": "error", "reason": "TLS handshake or certificate verification failed"}
    sample = parse_handshake(result.stderr)
    # A successful modern handshake doesn't establish the minimum. Only count the
    # peer's protocol_version alert (70) as rejection, never a generic network failure.
    sample["tls12"] = "inconclusive"
    try:
        legacy = handshake(host, "-tls1_2")
    except (OSError, subprocess.TimeoutExpired):
        return sample
    if legacy.returncode == 0:
        sample["tls12"] = "accepted"
    elif re.search(r"SSL alert number 70\b", legacy.stderr):
        sample["tls12"] = "rejected"
    return sample


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origin", type=hosts, help="Stockroom FASTAPI_PUBLIC_URL")
    args = parser.parse_args()
    try:
        version = subprocess.run(["openssl", "version"], capture_output=True, text=True, check=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        parser.error("Cannot run openssl version. Put OpenSSL 3.5 or later on PATH.")
    match = re.match(r"OpenSSL (\d+)\.(\d+)\.\d+", version)
    if not match or (int(match[1]), int(match[2])) < (3, 5):
        parser.error("Put OpenSSL 3.5 or later on PATH to check hybrid key exchange.")

    passed = True
    for host in args.origin:
        result = probe(host)
        if result["status"] != "hybrid" or result.get("tls12") != "rejected":
            passed = False
        timestamp = datetime.now(UTC).isoformat(timespec="seconds")
        print(json.dumps({"time": timestamp, "host": host, "openssl": match[0], **result}))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
