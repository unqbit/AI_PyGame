"""세 소셜 로그인 회사. OAuth2 인가 코드 방식에 state와 PKCE를 쓴다.

회사에서 받는 것은 그 회사의 사용자 번호 하나뿐이다. 이메일이나 이름은 묻지 않는다.
비밀값을 따로 보관하는 도우미가 있으면(settings.LOGIN_HELPER) code를 도우미에게 넘기고,
없으면 이 서버의 비밀값으로 회사에 직접 묻는다.
"""

import json
import socket
import time

from authlib.integrations.httpx_client import OAuth2Client

from api import settings

COMPANIES = {
    "google": {
        "authorize": "https://accounts.google.com/o/oauth2/v2/auth",
        "token": "https://oauth2.googleapis.com/token",
        "user": "https://openidconnect.googleapis.com/v1/userinfo",
        "scope": "openid",
        "id_field": "sub",
    },
    "github": {
        "authorize": "https://github.com/login/oauth/authorize",
        "token": "https://github.com/login/oauth/access_token",
        "user": "https://api.github.com/user",
        "scope": "",
        "id_field": "id",
    },
    "discord": {
        "authorize": "https://discord.com/oauth2/authorize",
        "token": "https://discord.com/api/oauth2/token",
        "user": "https://discord.com/api/users/@me",
        "scope": "identify",
        "id_field": "id",
    },
}

# 시험이 가짜 회사로 바꿔 끼우는 연결. 서버에서는 늘 None이라 실제 인터넷으로 간다
TRANSPORT = None

MAX_ANSWER = 4096  # 도우미의 답 한 줄의 가장 긴 크기(byte)


def callback_url(company):
    return f"{settings.ORIGIN}/api/auth/{company}/callback"


def client(company, secret=""):
    """그 회사와 이야기할 OAuth2 클라이언트. 로그인 주소만 만들 때는 비밀값 없이 쓴다."""
    return OAuth2Client(
        client_id=settings.client_id(company),
        client_secret=secret or None,
        scope=COMPANIES[company]["scope"] or None,
        redirect_uri=callback_url(company),
        code_challenge_method="S256",
        token_endpoint_auth_method="client_secret_post",  # noqa: S106 - 방식 이름이다
        timeout=10,
        transport=TRANSPORT,
    )


def login_url(company, state, verifier):
    """플레이어를 보낼 그 회사의 로그인 주소. 클라이언트 ID만 쓴다."""
    with client(company) as oauth:
        url, _ = oauth.create_authorization_url(
            COMPANIES[company]["authorize"], state=state, code_verifier=verifier
        )
    return url


def user_id(company, code, verifier):
    """돌아온 code로 그 회사의 사용자 번호를 받는다. 실패하면 예외가 난다."""
    if settings.LOGIN_HELPER:
        text = ask_helper(company, code, verifier)
    else:
        text = ask_company(company, code, verifier)
    if not 1 <= len(text) <= 255:
        raise ValueError("company user id is wrong")
    return text


def ask_company(company, code, verifier):
    """이 서버의 비밀값으로 code를 회사에 내고 사용자 번호를 받는다."""
    info = COMPANIES[company]
    with client(company, settings.secret(company)) as oauth:
        oauth.fetch_token(
            info["token"],
            code=code,
            code_verifier=verifier,
            headers={"Accept": "application/json"},
        )
        response = oauth.get(info["user"], headers={"Accept": "application/json"})
        response.raise_for_status()
        number = response.json()[info["id_field"]]
    return str(number)


def ask_helper(company, code, verifier):
    """도우미에게 JSON 한 줄을 보내고 답 한 줄을 받는다.

    끊기거나, 답이 늦거나, 답이 이상하거나, 도우미가 안 된다고 하면 예외가 난다.
    """
    question = json.dumps({"company": company, "code": code, "verifier": verifier})
    deadline = time.monotonic() + settings.HELPER_SECONDS
    answer = b""
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
        conn.settimeout(settings.HELPER_SECONDS)
        conn.connect(settings.LOGIN_HELPER)
        conn.sendall(question.encode() + b"\n")
        while not answer.endswith(b"\n"):
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError("login helper did not answer")
            conn.settimeout(left)
            piece = conn.recv(MAX_ANSWER)
            if not piece:
                raise ConnectionError("login helper closed the connection")
            answer += piece
            if len(answer) > MAX_ANSWER:
                raise ValueError("login helper answer is too long")
    reply = json.loads(answer)
    if not isinstance(reply, dict) or reply.get("ok") is not True:
        raise ValueError("login helper said no")
    number = reply.get("id")
    if not isinstance(number, str):
        raise ValueError("login helper id is not text")
    return number
