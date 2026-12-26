"""Configuration objects for splusx."""

from __future__ import annotations

from dataclasses import dataclass

from splusx.exceptions import SPlusConfigError


@dataclass(frozen=True, slots=True)
class SPlusConfig:
    """Immutable runtime configuration for Soroush Plus API sessions."""

    api_base_url: str = "https://api.splus.ir"
    timeout: float = 30.0
    connect_timeout: float = 10.0
    max_retries: int = 3
    retry_backoff: float = 0.5
    auto_retry_rate_limit: bool = True
    max_rate_limit_wait: float = 60.0
    max_connections: int = 100
    dns_cache_ttl: int = 300
    proxy: str | None = None
    user_agent: str = "splusx/0.6.0"
    slow_request_threshold_ms: float = 5000.0

    def __post_init__(self) -> None:
        if not self.api_base_url.startswith(("http://", "https://")):
            raise SPlusConfigError("api_base_url must start with http:// or https://")
        if self.timeout <= 0:
            raise SPlusConfigError("timeout must be positive")
        if self.connect_timeout <= 0:
            raise SPlusConfigError("connect_timeout must be positive")
        if self.max_retries < 0:
            raise SPlusConfigError("max_retries cannot be negative")
        if self.retry_backoff < 0:
            raise SPlusConfigError("retry_backoff cannot be negative")
        if self.max_connections < 1:
            raise SPlusConfigError("max_connections must be at least 1")
        if self.proxy is not None and not self.proxy.startswith(("http://", "https://", "socks5://")):
            raise SPlusConfigError("proxy must start with http://, https://, or socks5://")

    @property
    def normalized_base_url(self) -> str:
        return self.api_base_url.rstrip("/")

    def bot_url(self, token: str, method: str) -> str:
        return f"{self.normalized_base_url}/bot{token}/{method}"

    def file_url(self, token: str, file_path: str) -> str:
        clean_path = file_path.lstrip("/")
        return f"{self.normalized_base_url}/file/bot{token}/{clean_path}"
