#!/usr/bin/env python3
"""Authorize the dedicated Gmail account without printing credentials.

The resulting file contains a refresh token and must be treated as a secret.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import http.server
import json
import os
import secrets
import threading
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path
from typing import ClassVar

SCOPE = "https://mail.google.com/"


class Callback(http.server.BaseHTTPRequestHandler):
    result: ClassVar[dict[str, str]] = {}
    done: ClassVar[threading.Event] = threading.Event()

    def do_GET(self) -> None:
        query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        self.__class__.result = {key: values[0] for key, values in query.items()}
        body = b"Authorization received. You may close this tab and return to the terminal."
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        self.__class__.done.set()

    def log_message(self, *_: object) -> None:
        return


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("client_json", type=Path)
    parser.add_argument("--output", type=Path, default=Path(".gmail-oauth-token.json"))
    args = parser.parse_args()

    client = json.loads(args.client_json.read_text())["installed"]
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    state = secrets.token_urlsafe(24)

    server = http.server.HTTPServer(("127.0.0.1", 0), Callback)
    redirect_uri = f"http://127.0.0.1:{server.server_port}/"
    params = {
        "client_id": client["client_id"],
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": SCOPE,
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    url = client["auth_uri"] + "?" + urllib.parse.urlencode(params)
    print("Opening Google authorization in your browser. Sign in with the dedicated synthetic Gmail account.")
    print("If no browser opens, copy this URL into Chrome:", url, flush=True)
    if not webbrowser.open(url):
        print("Automatic browser launch failed; use the URL above.")
    while not Callback.done.wait(0.2):
        server.handle_request()
    server.server_close()

    if Callback.result.get("state") != state:
        raise SystemExit("OAuth state mismatch; authorization aborted")
    if "error" in Callback.result:
        raise SystemExit("Google authorization failed: " + Callback.result["error"])

    payload = urllib.parse.urlencode(
        {
            "client_id": client["client_id"],
            "client_secret": client["client_secret"],
            "code": Callback.result["code"],
            "code_verifier": verifier,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri,
        }
    ).encode()
    request = urllib.request.Request(client["token_uri"], data=payload, method="POST")
    with urllib.request.urlopen(request, timeout=30) as response:
        tokens = json.load(response)
    refresh_token = tokens.get("refresh_token")
    if not refresh_token:
        raise SystemExit("Google did not return a refresh token; revoke prior access and retry")

    output = {
        "client_id": client["client_id"],
        "client_secret": client["client_secret"],
        "refresh_token": refresh_token,
        "token_uri": client["token_uri"],
        "scope": SCOPE,
    }
    args.output.write_text(json.dumps(output, indent=2) + "\n")
    os.chmod(args.output, 0o600)
    print(f"OAuth refresh token saved securely to {args.output}. Do not commit or share this file.")


if __name__ == "__main__":
    main()
