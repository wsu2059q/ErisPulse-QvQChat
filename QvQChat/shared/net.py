"""公网 URL 校验：拒绝私网、回环、链路本地与云元数据地址。"""

from __future__ import annotations

import ipaddress
import socket
import urllib.parse
import urllib.request

__all__ = ["ensure_public_url", "public_opener"]


def _is_public_ip(value: str) -> bool:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    mapped = getattr(address, "ipv4_mapped", None)
    if mapped is not None:
        address = mapped
    return bool(address.is_global) and not address.is_multicast


def ensure_public_url(url: str) -> str:
    """校验 URL 解析到公网地址。

    :param url: [str] 待校验的 URL
    :return: str 原 URL
    :raises ValueError: 协议、凭据、端口或解析地址不允许时抛出
    """
    raw = str(url or "").strip()
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in raw):
        raise ValueError("URL contains control characters")
    try:
        parsed = urllib.parse.urlsplit(raw)
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError as exc:
        raise ValueError("invalid URL") from exc
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("unsupported URL")
    if parsed.username or parsed.password:
        raise ValueError("URL credentials are not allowed")
    try:
        infos = socket.getaddrinfo(parsed.hostname, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise ValueError("host resolution failed") from exc
    addresses = {str(info[4][0]) for info in infos}
    if not addresses or not all(_is_public_ip(address) for address in addresses):
        raise ValueError("URL does not resolve to a public address")
    return raw


class _PublicRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        ensure_public_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def public_opener() -> urllib.request.OpenerDirector:
    """返回带逐跳公网校验的 urllib opener。

    :return: OpenerDirector 仅允许重定向到公网地址的 opener
    """
    return urllib.request.build_opener(_PublicRedirectHandler())
