"""Server-side WeChat mini-program login exchange.

The AppSecret is read from the environment and is never sent to the client.
In demo mode this module is not called at all.
"""

from __future__ import annotations

import httpx

from .settings import Settings


class WeChatNotConfiguredError(RuntimeError):
    """Raised when WX_APPID / WX_SECRET are missing in non-demo mode."""


class WeChatLoginError(RuntimeError):
    """Raised when the WeChat login service rejects or fails a request."""


def exchange_code_for_openid(settings: Settings, code: str) -> str:
    if not settings.wechat_configured:
        raise WeChatNotConfiguredError(
            "WX_APPID and WX_SECRET must be configured when demo mode is off"
        )

    url = settings.wx_api_base.rstrip("/") + "/sns/jscode2session"
    params = {
        "appid": settings.wx_appid,
        "secret": settings.wx_secret,
        "js_code": code,
        "grant_type": "authorization_code",
    }
    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.get(url, params=params)
            response.raise_for_status()
            payload = response.json()
    except httpx.HTTPError as exc:
        raise WeChatLoginError("微信登录服务暂时不可用") from exc
    except ValueError as exc:
        raise WeChatLoginError("微信登录服务返回了无法解析的内容") from exc

    openid = payload.get("openid") if isinstance(payload, dict) else None
    if isinstance(openid, str) and openid:
        return openid

    errcode = payload.get("errcode") if isinstance(payload, dict) else None
    if errcode is not None:
        raise WeChatLoginError(f"微信登录未通过（errcode={errcode}）")
    raise WeChatLoginError("微信登录未通过")
