"""Arranque cómodo: `python -m app` (lee HOST/PORT/ENVIRONMENT del .env)."""

import threading
import webbrowser

import uvicorn

from app.core.config import get_settings


def main() -> None:
    settings = get_settings()
    settings.ensure_dirs()
    dev = settings.environment == "development"
    url = f"http://{'127.0.0.1' if settings.host == '0.0.0.0' else settings.host}:{settings.port}"
    print(f"\n  VozForge en {url}   (API: {url}/docs)   Ctrl+C para detener\n")
    if settings.open_browser:
        threading.Timer(2.0, lambda: webbrowser.open(url)).start()
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=dev,
        reload_dirs=["app"] if dev else None,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
