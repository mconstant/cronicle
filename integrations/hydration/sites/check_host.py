"""Run on the intended worker host. Only transmits randomly generated test data."""
import argparse
import getpass
import http.client
import json
import secrets
from urllib.parse import urlsplit


def check(origin, service, poller, expect_revoked=False):
    url = urlsplit(origin)
    if (url.scheme != "https" or not url.hostname or url.username or url.password
            or url.path not in ("", "/") or url.query or url.fragment or url.port not in (443, None)):
        raise ValueError("Use the exact published HTTPS Site origin")
    if not service or (not expect_revoked and not poller):
        raise ValueError("Both credentials are required")
    nonce = secrets.token_hex(16)
    payload = json.dumps({"nonce": nonce})
    service_header = {"OAI-Sites-Authorization": "Bearer " + service}
    poller_header = {"X-Cronicle-Probe": poller}
    rpc = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})

    def post(name, path, body, headers, expected):
        connection = http.client.HTTPSConnection(url.hostname, timeout=10)
        try:
            connection.request("POST", path, body, {"Content-Type": "application/json", **headers})
            response = connection.getresponse()
            passed = response.status in expected
            if name == "authenticated nonce":
                passed = passed and json.loads(response.read(1024)) == {"synthetic": True, "nonce": nonce}
            print(f"{name}: HTTP {response.status}, {'pass' if passed else 'fail'}")
            return passed
        finally:
            connection.close()

    gate = (301, 302, 303, 307, 308, 401, 403)
    if expect_revoked:
        return post("closed service route", "/probe", payload, service_header, (410,))

    checks = [
        post("anonymous", "/probe", payload, {}, gate),
        post("poller alone", "/probe", payload, poller_header, gate),
        post("service alone", "/probe", payload, service_header, (403,)),
        post("wrong poller", "/probe", payload, {**service_header, "X-Cronicle-Probe": "wrong"}, (403,)),
        post("service as visitor", "/mcp", rpc, service_header, (401, 403)),
        post("authenticated nonce", "/probe", payload, {**service_header, **poller_header}, (200,)),
    ]
    return all(checks)


if __name__ == "__main__":
    # A private terminal receives each secret without echo. HTTPSConnection
    # verifies TLS and never follows redirects or uses environment proxies.
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expect-revoked", action="store_true")
    args = parser.parse_args()
    origin = input("Exact private Site origin from Sites settings: ").strip()
    service = getpass.getpass("Site service-access token: ")
    poller = "" if args.expect_revoked else getpass.getpass("Temporary synthetic poller secret: ")
    raise SystemExit(0 if check(origin, service, poller, args.expect_revoked) else 1)
