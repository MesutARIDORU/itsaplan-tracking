"""Capture only a selected UI surface. No tracker calls or access to browser profiles."""

from contextlib import ExitStack, suppress
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit

from outbox import compact, image_data


class CaptureError(Exception):
    """A safe error code for the local receipt."""


def browser_path():
    if os.environ.get("CHROME_BIN"):
        return os.environ["CHROME_BIN"]
    for name in ("chromium", "chromium-browser", "google-chrome", "chrome-headless-shell", "msedge"):
        binary = shutil.which(name)
        if binary:
            return binary
    for folder in (Path("/Applications"), Path.home() / "Applications"):
        for name in ("Google Chrome", "Chromium", "Microsoft Edge"):
            binary = folder / f"{name}.app" / "Contents/MacOS" / name
            if binary.is_file():
                return str(binary)
    for var in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
        if os.environ.get(var):
            for name in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
                binary = Path(os.environ[var]) / name
                if binary.is_file():
                    return str(binary)
    for cache in ("puppeteer", "hyperframes/chrome", "ms-playwright"):
        folder = Path.home() / ".cache" / cache
        for binary in sorted(folder.glob("**/chrome-headless-shell"), reverse=True):
            if binary.is_file() and os.access(binary, os.X_OK):
                return str(binary)
    raise CaptureError("browser_unavailable")


def recipe(url, selector, width, height):
    parsed = urlsplit(url)
    if (parsed.scheme not in ("http", "https") or parsed.hostname not in ("127.0.0.1", "localhost", "::1")
            or parsed.username is not None or "?" in url or "#" in url or "\\" in url
            or any(c.isspace() or ord(c) < 32 for c in url) or len(url) > 1024):
        raise ValueError("Use a loopback URL without credentials, query or fragment")
    if not selector or not selector.strip() or len(selector) > 512:
        raise ValueError("Choose a unique, visible, shareable UI element with --selector")
    if not (240 <= width <= 4096 and 240 <= height <= 2400):
        raise ValueError("Choose a viewport from 240 x 240 through 4096 x 2400")
    return json.dumps(dict(url=url, selector=selector, width=width, height=height))


def render(target, directory):
    # Revalidate the local recipe on replay. Only the browser helper sees it.
    target = recipe(**json.loads(target))
    output = Path(directory) / "view.png"
    try:
        result = subprocess.run(["node", str(Path(__file__).with_suffix(".cjs")), browser_path(), str(output)],
                                input=target, text=True, capture_output=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        raise CaptureError("capture_unavailable") from None
    if result.returncode or not output.is_file():
        raise CaptureError("view_unavailable")
    try:
        image_data(output)
    except ValueError:
        raise CaptureError("invalid_screenshot") from None
    return output


def final_path(q, staged):
    """One private destination per baseline. Never search the checkout or a camera roll."""
    if staged and not staged["target"]:
        return q.path.with_name("after-" + staged["id"] + ".png")
    return None


def clean_final(path):
    if path:
        with suppress(OSError):
            path.unlink()


def stage(q, args):
    key = compact(args.key, 128)
    if not q.allowed():
        return "paused" if q.paused() else "tracking_disabled"
    if args.discard:
        with q.transaction():
            destination = final_path(q, q.staged(key))
            q.db.execute("DELETE FROM captures WHERE key=?", (key,))
            q.checkpoint(key, evidence_gap=None)
        clean_final(destination)
        return "discarded"
    if args.url is not None and not args.url:
        raise ValueError("Missing local URL")
    if not args.url and (args.selector or args.new_screen):
        raise ValueError("--selector and --new-screen require --url")
    target = recipe(args.url, args.selector, args.width, args.height) if args.url else None
    existing = q.staged(key)
    if existing:
        if existing["target"] != target:
            raise ValueError("Another view is staged for this key. Check it before replacing it.")
        return "already_captured"
    proposal = image_data(args.proposal)[1] if args.proposal else None
    with ExitStack() as stack:
        source = args.before
        if target and not args.new_screen:
            source = render(target, stack.enter_context(tempfile.TemporaryDirectory()))
        original = image_data(source)[1] if source else None
        return q.stage(key, target, original, proposal)


def record(q, args):
    """Replay just once at verification. A missing final view never blocks the summary."""
    if q.paused():
        return "paused", None
    done = args.state == "done"
    staged = q.staged(args.key) if done else None
    destination = final_path(q, staged)
    details = getattr(args, "detail", ())
    text_only = getattr(args, "no_ui", False)
    if not done and (args.before or args.after or args.proposal or details):
        raise ValueError("Stage the view with capture. Attach images only at verified completion.")
    if text_only and (staged or args.before or args.after or args.proposal or details):
        raise ValueError("A text-only record cannot replace a UI capture")
    after, warning = args.after, None
    with ExitStack() as stack:
        if staged and not q.allowed():
            return "tracking_disabled", None
        if staged and not after:
            if staged["target"]:
                try:
                    after = render(staged["target"], stack.enter_context(tempfile.TemporaryDirectory()))
                except CaptureError as exc:
                    warning = str(exc)
            elif destination.is_file():
                try:
                    image_data(destination)
                    after = destination
                except (ValueError, OSError):
                    warning = "invalid_after"
            else:
                warning = "after_required"
        if staged and after:
            original = q.one("SELECT original FROM captures WHERE id=?", staged["id"])
            if original and original[0] == image_data(after)[1]:
                after, warning = None, "unchanged_view"
        if not staged and after and args.before and image_data(after)[0] == image_data(args.before)[0]:
            return "needs_evidence", "unchanged_view"
        if done and not staged and not after and not text_only:
            prior = q.status(args.key)["outcome"]
            if args.before or args.proposal:
                return "needs_evidence", "after_required"
            if not prior or not (prior["queuedImages"] or prior["confirmedImages"]):
                warning = "capture_not_started"
        # Never let a retry send the original or supporting views without the final view.
        incomplete = staged and not after
        status = q.record(args.key, args.title, args.summary, args.state, args.issue, args.parent,
                          None if incomplete else args.before, after, None if incomplete else args.proposal,
                          staged["id"] if staged and after else None, plan=getattr(args, "plan", None),
                          details=() if incomplete else details, evidence_gap=warning)
        if staged and after and status in ("queued", "unchanged"):
            clean_final(destination)
        return status, warning
