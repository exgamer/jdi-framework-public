#!/usr/bin/env python3
"""A repository address without credentials — the one module that parses `scheme://userinfo@host` in the framework.

`split` — the address without userinfo and a mask of the secret it carried; `norm` — one form to compare addresses;
`scrub` — every address with userinfo in a free text (git's stderr) cleaned by `IN_TEXT`, its own expression for
addresses inside text; `credential_note` — the one warning text.
The mask is `leaks.hide` only: the secret itself never leaves this module.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "guard"))
import leaks  # noqa: E402

AUTHORITY = re.compile(r"^([A-Za-z][A-Za-z0-9+.-]*)://([^/?#]*)(.*)$", re.DOTALL)
IN_TEXT = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*://)[^/?#\s'\"<>]*@")  # userinfo up to the LAST `@` before a delimiter
WEB = ("http", "https")


def split(url: str) -> tuple[str, str | None]:
    """(address without userinfo, mask or None). The mask is set when userinfo has a password (any scheme) or the
    scheme is http(s) and userinfo exists; the secret is the password, else the name. A path or SCP form — as is."""
    url = str(url or "")
    m = AUTHORITY.match(url)
    if not m or "@" not in m.group(2):
        return url, None
    scheme, authority, rest = m.groups()
    userinfo, host = authority.rsplit("@", 1)
    name, _, password = userinfo.partition(":")
    mask = leaks.hide(password or name) if password or scheme.lower() in WEB else None
    return f"{scheme}://{host}{rest}", mask


def norm(url: str) -> str:
    """`git@host:a/b.git`, `https://host/a/b`, `ssh://git@host:22/a/b/` → `host/a/b`: no scheme, userinfo, port,
    `.git`, trailing `/`, case."""
    u = re.sub(r"^[\w.+-]+://", "", split(url)[0].strip().lower())
    u = re.sub(r"^[^@/]+@", "", u)
    u = re.sub(r"^([^/:]+):(\d+/)?", r"\1/", u)
    return u.removesuffix("/").removesuffix(".git")


def scrub(text: str) -> str:
    """Every `scheme://userinfo@` of a text → `scheme://` by `IN_TEXT` (not `split`: in free text an address has no
    clear end; the same rule — userinfo up to the last `@`); a text without an address is unchanged."""
    return IN_TEXT.sub(lambda m: m.group(1), str(text or ""))


def credential_note(where: str, mask: str) -> str:
    """The one warning line for an address that carries credentials; `where` names the place."""
    return f"{where} carries credentials ({mask}) — use SSH or a credential helper"
