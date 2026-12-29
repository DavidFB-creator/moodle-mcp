"""Fetch a Moodle Web Services token via one of several methods.

Methods:
  local          POST login/token.php with username/password.
                 Works for native Moodle accounts. Fails on SSO-only sites.
  web            Open user/managetoken.php in the browser. After SSO login,
                 copy the displayed token. Best for SSO sites that allow
                 users to self-serve tokens. Fragile: some Moodle themes
                 show a non-API field that looks like a valid token.
  mobile         Default. Launches a Playwright-controlled Chromium, you
                 complete SSO inside it, and the moodlemobile:// redirect
                 is captured at the network level. Verifies the signature
                 against md5(wwwroot + passport). Works with Microsoft
                 Azure AD, Google, SAML, OAuth — any real-browser SSO.
                 Falls back to the installed Chrome/Edge when Windows
                 blocks Playwright's unsigned Chromium.
  manual-mobile  Same flow but in your default browser; you paste the
                 resulting moodlemobile:// URL by hand. Fallback when
                 Playwright can't run (e.g. headless server, no GUI).

By default the token is written to ./.env (chmod 600) and only a masked
preview is shown. Pass --stdout to print the full token instead (for use
in pipes/redirects); never let it land in scrollback.

Any link inside the site works as the address: the helper finds the Moodle
it belongs to. With --find it only describes that site and exits.

Usage:
  mcp-moodle-token https://moodle.example.org
  mcp-moodle-token https://moodle.example.org/course/view.php?id=3 --find
  mcp-moodle-token https://moodle.example.org --method web
  mcp-moodle-token https://moodle.example.org --method local --user jdoe
  mcp-moodle-token https://moodle.example.org --method manual-mobile
  mcp-moodle-token https://moodle.example.org --env-file path/.env
  mcp-moodle-token https://moodle.example.org --stdout > my-token.txt
"""

from __future__ import annotations

import argparse
import base64
import getpass
import hashlib
import html
import io
import os
import re
import secrets
import shutil
import sys
import webbrowser
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from .server import is_insecure_url

_MOODLEMOBILE_RE = re.compile(r"moodlemobile://token=([A-Za-z0-9+/=]+)")


@dataclass
class Site:
    """What a Moodle says about itself before anyone signs in."""

    name: str
    url: str
    mobile_access: bool
    browser_login: bool


def _candidate_bases(link: str) -> list[str]:
    """Addresses a link's Moodle could have, from the deepest folder to the root."""
    parts = urlsplit(link)
    folders = [folder for folder in parts.path.split("/") if folder]
    if folders and "." in folders[-1]:
        folders.pop()
    root = f"{parts.scheme}://{parts.netloc}"
    return [
        "/".join([root, *folders[:depth]]) for depth in range(len(folders), -1, -1)
    ]


def _public_config(client: httpx.Client, base: str) -> dict | None:
    """The settings Moodle publishes for its mobile app, or None if not a Moodle."""
    call = {"index": 0, "methodname": "tool_mobile_get_public_config", "args": {}}
    try:
        r = client.post(f"{base}/lib/ajax/service-nologin.php", json=[call])
        config = r.json()[0]["data"]
        return config if config["wwwroot"] else None
    except (httpx.HTTPError, ValueError, LookupError, TypeError):
        return None


def find_site(link: str, client: httpx.Client | None = None) -> Site | None:
    """Find the Moodle that a link belongs to, without signing in."""
    if "://" not in link:
        link = f"https://{link}"
    with client or httpx.Client(timeout=15.0) as http:
        candidates = _candidate_bases(link)
        config = next(filter(None, (_public_config(http, c) for c in candidates)), None)
        if config is None:
            # The site may have moved: try wherever the link leads now.
            try:
                final = str(http.get(link, follow_redirects=True).url)
            except (httpx.HTTPError, httpx.InvalidURL):
                return None
            moved = [c for c in _candidate_bases(final) if c not in candidates]
            config = next(filter(None, (_public_config(http, c) for c in moved)), None)
    if config is None:
        return None
    return Site(
        name=html.unescape(str(config.get("sitename") or "Moodle")),
        url=config["wwwroot"].rstrip("/"),
        mobile_access=bool(config.get("enablemobilewebservice")),
        # 2 and 3 are Moodle's "via browser" login types. With type 1 the
        # browser flow only works if the site offers an external provider.
        browser_login=config.get("typeoflogin") in (2, 3)
        or bool(config.get("identityproviders")),
    )


def _print_site(site: Site) -> None:
    print(f"Name: {site.name}")
    print(f"Address: {site.url}")
    print(f"Mobile app access: {'on' if site.mobile_access else 'off'}")
    print(f"Sign-in: {'browser' if site.browser_login else 'username and password'}")


def _decode_payload(b64: str) -> tuple[str | None, str | None]:
    """Decode a moodlemobile token payload into (signature, token)."""
    try:
        decoded = base64.b64decode(b64).decode("utf-8", errors="replace")
    except Exception as e:
        print(f"  Base64 decode failed: {e}", file=sys.stderr)
        return None, None
    parts = decoded.split(":::")
    if len(parts) < 2:
        # Never print the payload: it may contain the token.
        print("  Unexpected payload format.", file=sys.stderr)
        return None, None
    return parts[0], parts[1]


def _verify_signature(signature: str, base: str, passport: str) -> bool:
    """Moodle signs the response with md5(wwwroot + passport)."""
    expected = hashlib.md5(f"{base}{passport}".encode()).hexdigest()
    return signature == expected


def _ask(prompt: str) -> str:
    """input() writes its prompt to stdout, which --stdout reserves for the token."""
    print(prompt, end="", file=sys.stderr, flush=True)
    return input().strip()


def method_local(base: str, username: str | None) -> str | None:
    if username is None:
        username = _ask("  Username: ")
    password = getpass.getpass("  Password: ")
    try:
        r = httpx.post(
            f"{base}/login/token.php",
            data={
                "username": username,
                "password": password,
                "service": "moodle_mobile_app",
            },
            timeout=30.0,
        )
        r.raise_for_status()
        data = r.json()
    except httpx.HTTPError as e:
        print(f"  HTTP error: {e}", file=sys.stderr)
        return None

    if "token" in data:
        return data["token"]
    err = data.get("errorcode") or data.get("error") or data
    print(f"  Rejected: {err}", file=sys.stderr)
    return None


def method_web(base: str) -> str | None:
    url = f"{base}/user/managetoken.php"
    print(f"  Opening {url}", file=sys.stderr)
    print("  Complete SSO if prompted, then look under 'Moodle mobile web", file=sys.stderr)
    print("  service' (or similar). Copy the token and paste it below.", file=sys.stderr)
    try:
        webbrowser.open(url)
    except Exception:
        pass
    token = getpass.getpass("  Paste token (hidden, empty to skip): ").strip()
    return token or None


def _ensure_playwright_chromium() -> bool:
    """Install Playwright's Chromium binary on demand, once."""
    import subprocess

    print(
        "  Playwright's Chromium isn't installed yet.",
        "  Installing now (~150MB, one-time)…",
        sep="\n",
        file=sys.stderr,
    )
    result = subprocess.run(
        [sys.executable, "-m", "playwright", "install", "chromium"],
        capture_output=False,
    )
    return result.returncode == 0


# None = Playwright's own Chromium; the rest are installed browsers.
_BROWSER_CHANNELS = (None, "chrome", "msedge")


def _launch_browser(p, playwright_error: type[Exception]):
    """Launch a visible browser: Playwright's Chromium, else Chrome, else Edge.

    Playwright's Chromium build is unsigned, so Windows Smart App Control
    (and similar policies) can refuse to run it ("spawn UNKNOWN"). The
    system's Chrome/Edge are signed and Playwright drives them the same way,
    each with a throwaway profile. Playwright's Chromium is only downloaded
    (~150MB) when none of them can start.
    """
    for channel in _BROWSER_CHANNELS:
        name = channel or "Playwright Chromium"
        try:
            browser = p.chromium.launch(headless=False, channel=channel)
        except playwright_error as e:
            reason = (str(e).splitlines() or ["unknown error"])[0]
            print(f"  {name} unavailable: {reason}", file=sys.stderr)
            continue
        print(f"  Using {name}.", file=sys.stderr)
        return browser

    if not _ensure_playwright_chromium():
        print("  Chromium install failed.", file=sys.stderr)
        return None
    return p.chromium.launch(headless=False)


def method_mobile(base: str) -> str | None:
    """Launch a Playwright-controlled Chromium, auto-capture token.

    Plain pywebview-style approaches stall inside Microsoft Azure AD's
    auto-form-submit step (third-party cookies and SSO JS quirks). A real
    Chromium instance driven by Playwright handles every common SSO
    provider, and Playwright lets us intercept the moodlemobile:// URL
    at the network-request layer regardless of whether Moodle emits a
    server-side 303 or a JS-based redirect.
    """
    try:
        from playwright.sync_api import (  # type: ignore
            Error as PlaywrightError,
            sync_playwright,
        )
    except ImportError as e:
        print(
            f"  playwright not available ({e}).",
            "  Use --method manual-mobile, or run:",
            "    pip install playwright && playwright install chromium",
            sep="\n",
            file=sys.stderr,
        )
        return None

    import time

    passport = secrets.token_hex(16)
    launch = (
        f"{base}/admin/tool/mobile/launch.php"
        f"?service=moodle_mobile_app&passport={passport}&urlscheme=moodlemobile"
    )

    captured: dict[str, str | None] = {"url": None}

    print(f"  Launching browser (passport: {passport[:8]}…).", file=sys.stderr)
    print("  Complete SSO in the window that opens. It will close itself", file=sys.stderr)
    print("  the moment the moodlemobile:// redirect fires.", file=sys.stderr)

    try:
        with sync_playwright() as p:
            browser = _launch_browser(p, PlaywrightError)
            if browser is None:
                return None

            context = browser.new_context()
            page = context.new_page()

            def on_request(request):
                if captured["url"]:
                    return
                if request.url.startswith("moodlemobile://"):
                    captured["url"] = request.url

            def on_response(response):
                # Some Moodle versions emit a server-side 303 instead of JS.
                # The Location header carries the moodlemobile URL.
                if captured["url"]:
                    return
                if 300 <= response.status < 400:
                    loc = response.headers.get("location", "")
                    if loc.startswith("moodlemobile://"):
                        captured["url"] = loc

            page.on("request", on_request)
            page.on("response", on_response)

            try:
                page.goto(launch, wait_until="domcontentloaded")
            except PlaywrightError:
                # Goto can raise once Chromium hits moodlemobile:// — ignore.
                pass

            deadline = time.time() + 300
            last_url = None
            while time.time() < deadline and captured["url"] is None:
                if page.is_closed():
                    print("  Window closed before SSO finished.", file=sys.stderr)
                    break
                try:
                    current = page.url
                except PlaywrightError:
                    current = ""
                if current and current != last_url:
                    # Queries and fragments can carry login secrets.
                    shown = current.split("?", 1)[0].split("#", 1)[0]
                    print(
                        f"  [{time.strftime('%H:%M:%S')}] page: {shown[:90]}",
                        file=sys.stderr,
                    )
                    last_url = current
                # Secondary path: scrape the DOM for a JS-emitted URL.
                if not captured["url"]:
                    try:
                        m = _MOODLEMOBILE_RE.search(page.content())
                        if m:
                            captured["url"] = f"moodlemobile://token={m.group(1)}"
                    except PlaywrightError:
                        pass
                page.wait_for_timeout(400)

            try:
                browser.close()
            except Exception:
                pass
    except Exception as e:
        shown = re.sub(r"moodlemobile://\S+", "moodlemobile://…", str(e))
        print(f"  Playwright error: {shown}", file=sys.stderr)
        return None

    raw = captured["url"]
    if not raw:
        print(
            "  Timed out without capturing a token.",
            "  Re-run with --method manual-mobile as a fallback.",
            sep="\n",
            file=sys.stderr,
        )
        return None

    if "token=" not in raw:
        print("  The captured redirect carries no token.", file=sys.stderr)
        return None

    b64 = raw.split("token=", 1)[1].split("&", 1)[0].split("#", 1)[0]
    signature, token = _decode_payload(b64)
    if not token:
        return None
    if not _verify_signature(signature or "", base, passport):
        print(
            "  WARNING: signature missing or wrong. "
            "Token captured but origin not verified — refusing.",
            file=sys.stderr,
        )
        return None
    return token


def method_manual_mobile(base: str) -> str | None:
    passport = secrets.token_hex(16)
    launch = (
        f"{base}/admin/tool/mobile/launch.php"
        f"?service=moodle_mobile_app&passport={passport}&urlscheme=moodlemobile"
    )
    print(f"  Opening {launch}", file=sys.stderr)
    print("  Complete SSO. The browser will try to open a moodlemobile://", file=sys.stderr)
    print("  URL and show an error — that's expected. Copy the full URL", file=sys.stderr)
    print("  from the address bar (or the error message) and paste below.", file=sys.stderr)
    try:
        webbrowser.open(launch)
    except Exception:
        pass

    raw = getpass.getpass("  Paste moodlemobile://... URL (hidden): ").strip()
    if not raw or "token=" not in raw:
        print("  No token= found in URL", file=sys.stderr)
        return None

    b64 = raw.split("token=", 1)[1].split("&", 1)[0].split("#", 1)[0]
    signature, token = _decode_payload(b64)
    if not token:
        return None
    if not _verify_signature(signature or "", base, passport):
        print(
            "  WARNING: signature missing or wrong. "
            "Token captured but origin not verified — refusing.",
            file=sys.stderr,
        )
        return None
    return token


def write_env(env_file: Path, base: str, token: str) -> None:
    env_file = env_file.expanduser().resolve()
    env_file.parent.mkdir(parents=True, exist_ok=True)
    preserved: list[str] = []
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith(("MOODLE_URL=", "MOODLE_TOKEN=")):
                continue
            preserved.append(line)
    body = "\n".join(preserved + [f"MOODLE_URL={base}", f"MOODLE_TOKEN={token}"])
    # Restrict the file before the token goes in, not after.
    env_file.touch(mode=0o600)
    env_file.chmod(0o600)
    env_file.write_text(body + "\n", encoding="utf-8")
    print(f"  Wrote {env_file} (chmod 600)", file=sys.stderr)


def mask(token: str) -> str:
    if len(token) <= 8:
        return "*" * len(token)
    return f"{token[:4]}…{token[-4:]} ({len(token)} chars)"


def main() -> int:
    # Windows pipes default to cp1252, which can't encode the → and … used in
    # messages; replace them instead of crashing mid-login.
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="replace")

    p = argparse.ArgumentParser(
        description="Fetch a Moodle Web Services token.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "moodle_url", help="Your Moodle, or any link in it: https://moodle.example.org"
    )
    p.add_argument(
        "--find",
        action="store_true",
        help="Only show which Moodle the link belongs to and how to sign in.",
    )
    p.add_argument(
        "--method",
        choices=["auto", "local", "web", "mobile", "manual-mobile"],
        default="auto",
        help=(
            "auto: 'local' if --user is given or the site has no browser "
            "sign-in, else 'mobile' (Playwright Chromium). "
            "'mobile' is the cross-SSO default."
        ),
    )
    p.add_argument("--user", help="Username (enables auto-trying 'local').")
    p.add_argument(
        "--env-file",
        type=Path,
        default=Path(".env"),
        help="Where to write MOODLE_URL/MOODLE_TOKEN (default: ./.env, chmod 600).",
    )
    p.add_argument(
        "--stdout",
        action="store_true",
        help="Print the raw token to stdout instead of writing a file.",
    )
    args = p.parse_args()

    site = find_site(args.moodle_url)
    if args.find:
        if site is None:
            print("No Moodle found at that address.", file=sys.stderr)
            return 1
        _print_site(site)
        return 0

    base = site.url if site else args.moodle_url.rstrip("/")
    if site is None:
        print("WARNING: that address doesn't look like a Moodle.", file=sys.stderr)
    else:
        print(f"{site.name} ({site.url})", file=sys.stderr)
        if not site.mobile_access:
            print(
                "WARNING: this site has mobile app access turned off, so it will "
                "probably refuse to give a token.",
                file=sys.stderr,
            )
    if is_insecure_url(base):
        print(
            "WARNING: the URL is not https, your login and token travel unencrypted.",
            file=sys.stderr,
        )

    if args.method == "auto":
        browser_login = site is None or site.browser_login
        methods = ["local"] if args.user or not browser_login else []
        if browser_login:
            methods.append("mobile")
    else:
        methods = [args.method]

    runners = {
        "local": lambda: method_local(base, args.user),
        "web": lambda: method_web(base),
        "mobile": lambda: method_mobile(base),
        "manual-mobile": lambda: method_manual_mobile(base),
    }

    token: str | None = None
    for i, m in enumerate(methods):
        print(f"\n→ Method: {m}", file=sys.stderr)
        token = runners[m]()
        if token:
            break
        if i < len(methods) - 1:
            ans = _ask("  Try next method? [Y/n] ").lower()
            if ans == "n":
                break

    if not token:
        print("\nNo token obtained.", file=sys.stderr)
        return 2

    if args.stdout:
        print(token)
    else:
        write_env(args.env_file, base, token)
        print(f"  Token: {mask(token)}", file=sys.stderr)
        env_path = args.env_file.expanduser().resolve()
        print(
            "\nNext step — register the server with Claude Code "
            "(the token stays in the .env file, not in Claude's config):\n"
            f'  claude mcp add moodle --scope user -- "{_server_command()}" '
            f'--env-file "{env_path}"\n'
            "Other clients: see docs/clients.md.",
            file=sys.stderr,
        )
    return 0


def _server_command() -> str:
    """Path to the mcp-moodle launcher installed alongside this script."""
    name = "mcp-moodle.exe" if os.name == "nt" else "mcp-moodle"
    sibling = Path(sys.executable).with_name(name)
    if sibling.exists():
        return str(sibling)
    return shutil.which("mcp-moodle") or "mcp-moodle"


if __name__ == "__main__":
    sys.exit(main())
