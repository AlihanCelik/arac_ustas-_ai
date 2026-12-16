from __future__ import annotations

import hmac
from fastapi import Header, HTTPException, Request, status


async def verify_api_key(
    request: Request,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> None:
    """
    Opsiyonel API anahtarı koruması.
    Ortam değişkeninde API_KEY boş bırakıldıysa (yerel geliştirme) geçişe izin verir;
    doluysa sabit-zamanlı (timing-safe) doğrulama zorunlu kılar.
    """
    expected = getattr(request.app.state, "settings", None)
    secret = expected.api_key if expected else ""
    if not secret:
        return
    if not x_api_key or not hmac.compare_digest(x_api_key, secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Geçersiz veya eksik X-API-Key başlığı.",
        )
