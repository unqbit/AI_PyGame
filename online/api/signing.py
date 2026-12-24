"""쿠키에 담는 값을 서명한다. 서명이 맞아야 서버가 쓴 값으로 믿는다.

값은 `내용.서명` 꼴이다. 내용은 JSON을 base64url로 적은 것이고 끝나는 때를 함께 담는다.
서명은 서버만 아는 쿠키 키로 만든 HMAC-SHA256이다.
"""

import base64
import hashlib
import hmac
import json
import time

from api import settings


def _key():
    key = settings.secret("cookie-key")
    if not key:
        raise RuntimeError("cookie-key credential is missing")
    return key.encode("utf-8")


def _b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def sign(kind, values, minutes):
    """values(사전)를 서명한 글자로 만든다. kind는 쓰임새이고 다른 쿠키로 바꿔 쓰지 못하게 한다."""
    body = {"kind": kind, "until": int(time.time()) + minutes * 60, "values": values}
    text = _b64(json.dumps(body, separators=(",", ":")).encode("utf-8"))
    mac = hmac.new(_key(), text.encode("ascii"), hashlib.sha256).digest()
    return text + "." + _b64(mac)


def unsign(kind, signed):
    """서명이 맞고 지나지 않았으면 values를, 아니면 None을 돌려준다."""
    if not signed or signed.count(".") != 1:
        return None
    text, mac = signed.split(".")
    good = _b64(hmac.new(_key(), text.encode("ascii"), hashlib.sha256).digest())
    if not hmac.compare_digest(mac, good):
        return None
    try:
        body = json.loads(_unb64(text))
    except ValueError:
        return None
    if body.get("kind") != kind or body.get("until", 0) < time.time():
        return None
    return body.get("values")
