"""세 소셜 로그인 회사. OAuth2 인가 코드 방식에 state와 PKCE를 쓴다.

회사에서 받는 것은 그 회사의 사용자 번호 하나뿐이다. 이메일이나 이름은 묻지 않는다.
"""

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


def callback_url(company):
    return f"{settings.ORIGIN}/api/auth/{company}/callback"


def client(company):
    """그 회사와 이야기할 OAuth2 클라이언트."""
    return OAuth2Client(
        client_id=settings.client_id(company),
        client_secret=settings.secret(company),
        scope=COMPANIES[company]["scope"] or None,
        redirect_uri=callback_url(company),
        code_challenge_method="S256",
        token_endpoint_auth_method="client_secret_post",  # noqa: S106 - 방식 이름이다
        timeout=10,
        transport=TRANSPORT,
    )


def login_url(company, state, verifier):
    """플레이어를 보낼 그 회사의 로그인 주소."""
    with client(company) as oauth:
        url, _ = oauth.create_authorization_url(
            COMPANIES[company]["authorize"], state=state, code_verifier=verifier
        )
    return url


def user_id(company, code, verifier):
    """돌아온 code를 회사에 내고 그 회사의 사용자 번호를 받는다. 실패하면 예외가 난다."""
    info = COMPANIES[company]
    with client(company) as oauth:
        oauth.fetch_token(
            info["token"],
            code=code,
            code_verifier=verifier,
            headers={"Accept": "application/json"},
        )
        response = oauth.get(info["user"], headers={"Accept": "application/json"})
        response.raise_for_status()
        number = response.json()[info["id_field"]]
    text = str(number)
    if not 1 <= len(text) <= 255:
        raise ValueError("company user id is wrong")
    return text
