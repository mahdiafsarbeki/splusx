"""High-performance aiohttp transport with connection pooling, multipart, streaming download, and retries."""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any, TypeVar

from splusx.config import SPlusConfig
from splusx.exceptions import (
    SPlusAPIError,
    SPlusDecodeError,
    SPlusNetworkError,
    SPlusServerError,
    build_api_error,
)
from splusx.logging import classify_error, get_logger
from splusx.methods.base import BaseMethod
from splusx.transport.base import BaseSession
from splusx.types.base import InputFile, ResponseParameters

T = TypeVar("T")

logger = get_logger("transport")


class AiohttpSession(BaseSession):
    """Async HTTP session backed by aiohttp with Keep-Alive pooling and automatic retries."""

    def __init__(self, config: SPlusConfig | None = None) -> None:
        self.config = config or SPlusConfig()
        self._session: Any | None = None

    async def _ensure_session(self) -> Any:
        if self._session is None or self._session.closed:
            import aiohttp

            connector_kwargs: dict[str, Any] = {
                "limit": self.config.max_connections,
                "ttl_dns_cache": self.config.dns_cache_ttl,
                "enable_cleanup_closed": True,
                "keepalive_timeout": 30.0,
            }
            if sys.platform == "win32" and hasattr(aiohttp, "ThreadedResolver"):
                connector_kwargs["resolver"] = aiohttp.ThreadedResolver()
            connector = aiohttp.TCPConnector(**connector_kwargs)
            headers = {"User-Agent": self.config.user_agent} if self.config.user_agent else None
            self._session = aiohttp.ClientSession(connector=connector, headers=headers)
            logger.debug(
                "Session ready (%s, pool=%d)",
                self.config.normalized_base_url,
                self.config.max_connections,
            )
        return self._session

    async def make_request(self, token: str, method: BaseMethod[T]) -> T:
        import aiohttp

        session = await self._ensure_session()
        api_method = method.__api_method__
        url = self.config.bot_url(token, api_method)
        payload, files = method.build_request_data()
        req_timeout = method.request_timeout(self.config.timeout)
        client_timeout = aiohttp.ClientTimeout(
            total=req_timeout,
            connect=self.config.connect_timeout,
        )
        req_kwargs: dict[str, Any] = {"timeout": client_timeout}
        if self.config.proxy is not None:
            req_kwargs["proxy"] = self.config.proxy

        is_polling = api_method == "getUpdates"
        max_attempts = 1 if is_polling else self.config.max_retries + 1

        for attempt in range(1, max_attempts + 1):
            started = time.perf_counter()
            file_note = f" ({len(files)} file{'s' if len(files) != 1 else ''})" if files else ""
            logger.debug(
                "-> %s%s",
                api_method,
                file_note,
                extra={"method": api_method, "attempt": attempt},
            )

            try:
                if files:
                    form = self._build_multipart(payload, files)
                    resp_ctx = session.post(url, data=form, **req_kwargs)
                else:
                    resp_ctx = session.post(url, json=payload, **req_kwargs)

                async with resp_ctx as response:
                    raw_text = await response.text()
                    duration_ms = round((time.perf_counter() - started) * 1000, 1)

                    if response.status >= 500:
                        if attempt < max_attempts:
                            delay = self.config.retry_backoff * (2 ** (attempt - 1))
                            logger.warning(
                                "[SERVER_DOWN] HTTP %d on %s - retry in %.1fs",
                                response.status,
                                api_method,
                                delay,
                                extra={
                                    "method": api_method,
                                    "status": response.status,
                                    "duration_ms": duration_ms,
                                    "attempt": attempt,
                                    "error_kind": "SERVER_DOWN",
                                },
                            )
                            await asyncio.sleep(delay)
                            continue
                        # Final attempt returned 5xx: parse JSON if present, otherwise raise SPlusServerError
                        try:
                            data = self._parse_json(api_method, raw_text)
                        except SPlusDecodeError:
                            snippet = raw_text.strip()[:300] or f"HTTP {response.status}"
                            raise SPlusServerError(
                                snippet,
                                method=api_method,
                                error_code=response.status,
                            ) from None
                        result = self._unwrap_response(api_method, data, response.status)
                        return method.parse_result(result)

                    data = self._parse_json(api_method, raw_text)
                    result = self._unwrap_response(api_method, data, response.status)
                    if (
                        api_method != "getUpdates"
                        and self.config.slow_request_threshold_ms > 0
                        and duration_ms >= self.config.slow_request_threshold_ms
                    ):
                        logger.warning(
                            "[SLOW_NETWORK] Slow %s (%.0fms)",
                            api_method,
                            duration_ms,
                            extra={
                                "method": api_method,
                                "status": response.status,
                                "duration_ms": duration_ms,
                                "error_kind": "SLOW_NETWORK",
                            },
                        )
                    else:
                        logger.debug(
                            "<- %s %d (%.0fms)",
                            api_method,
                            response.status,
                            duration_ms,
                            extra={
                                "method": api_method,
                                "status": response.status,
                                "duration_ms": duration_ms,
                            },
                        )
                    return method.parse_result(result)

            except SPlusAPIError as exc:
                if (
                    exc.retry_after is not None
                    and self.config.auto_retry_rate_limit
                    and exc.retry_after <= self.config.max_rate_limit_wait
                    and attempt < max_attempts
                ):
                    kind, _, clean_msg = classify_error(exc, method=api_method)
                    logger.warning(
                        "[%s] %s (%d/%d)",
                        kind,
                        clean_msg,
                        attempt + 1,
                        max_attempts,
                        extra={
                            "method": api_method,
                            "retry_after": exc.retry_after,
                            "attempt": attempt,
                            "error_kind": kind,
                        },
                    )
                    await asyncio.sleep(exc.retry_after)
                    continue
                kind, level, clean_msg = classify_error(exc, method=api_method)
                logger.log(
                    level,
                    "[%s] %s",
                    kind,
                    clean_msg,
                    extra={"method": api_method, "status": exc.error_code, "error_kind": kind},
                )
                setattr(exc, "_splus_logged", True)
                raise

            except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
                duration_ms = round((time.perf_counter() - started) * 1000, 1)
                kind, _, clean_msg = classify_error(exc, method=api_method)
                if attempt < max_attempts:
                    delay = self.config.retry_backoff * (2 ** (attempt - 1))
                    logger.warning(
                        "[%s] %s - retry %d/%d in %.1fs",
                        kind,
                        clean_msg,
                        attempt + 1,
                        max_attempts,
                        delay,
                        extra={
                            "method": api_method,
                            "duration_ms": duration_ms,
                            "attempt": attempt,
                            "error_kind": kind,
                        },
                    )
                    await asyncio.sleep(delay)
                    continue
                net_err = SPlusNetworkError(
                    f"Network error calling {api_method}: {exc}",
                    method=api_method,
                    cause=exc,
                )
                if not is_polling:
                    logger.error(
                        "[%s] %s (%s)",
                        kind,
                        clean_msg,
                        api_method,
                        extra={"method": api_method, "duration_ms": duration_ms, "error_kind": kind},
                    )
                    setattr(net_err, "_splus_logged", True)
                raise net_err from exc

        raise SPlusNetworkError(f"Request {api_method} exhausted retries", method=api_method)

    async def download_file(
        self,
        token: str,
        file_path: str,
        destination: Path | None = None,
    ) -> bytes | Path:
        import aiohttp

        session = await self._ensure_session()
        url = self.config.file_url(token, file_path)
        client_timeout = aiohttp.ClientTimeout(
            total=max(self.config.timeout, 60.0),
            connect=self.config.connect_timeout,
        )
        req_kwargs: dict[str, Any] = {"timeout": client_timeout}
        if self.config.proxy is not None:
            req_kwargs["proxy"] = self.config.proxy

        started = time.perf_counter()
        logger.debug("Downloading file %s", file_path, extra={"method": "downloadFile"})

        try:
            async with session.get(url, **req_kwargs) as response:
                if response.status != 200:
                    raise build_api_error(
                        method="downloadFile",
                        description=f"Failed to download file ({file_path}): HTTP {response.status}",
                        error_code=response.status,
                    )

                if destination is not None:
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    with destination.open("wb") as fh:
                        async for chunk in response.content.iter_chunked(65536):
                            fh.write(chunk)
                    duration_ms = round((time.perf_counter() - started) * 1000, 1)
                    logger.debug(
                        "Downloaded %s -> %s in %.1fms",
                        file_path,
                        destination,
                        duration_ms,
                        extra={"method": "downloadFile", "duration_ms": duration_ms},
                    )
                    return destination

                data = await response.read()
                duration_ms = round((time.perf_counter() - started) * 1000, 1)
                logger.debug(
                    "Downloaded %s (%d bytes) in %.1fms",
                    file_path,
                    len(data),
                    duration_ms,
                    extra={"method": "downloadFile", "duration_ms": duration_ms},
                )
                return data
        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            raise SPlusNetworkError(
                f"Network error downloading {file_path}: {exc}",
                method="downloadFile",
                cause=exc,
            ) from exc

    @staticmethod
    def _build_multipart(payload: dict[str, Any], files: dict[str, InputFile]) -> Any:
        import aiohttp

        form = aiohttp.FormData()
        for key, value in payload.items():
            if isinstance(value, (dict, list)):
                form.add_field(key, json.dumps(value, ensure_ascii=False))
            elif isinstance(value, bool):
                form.add_field(key, "true" if value else "false")
            else:
                form.add_field(key, str(value))

        for field_name, input_file in files.items():
            filename, content, content_type = input_file.read_payload()
            form.add_field(
                field_name,
                content,
                filename=filename,
                content_type=content_type or "application/octet-stream",
            )
        return form

    @staticmethod
    def _parse_json(api_method: str, raw_text: str) -> dict[str, Any]:
        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise SPlusDecodeError(
                f"Invalid JSON from {api_method}: {exc}",
                method=api_method,
                raw_text=raw_text[:500],
            ) from exc
        if not isinstance(parsed, dict):
            raise SPlusDecodeError(
                f"Expected JSON object from {api_method}, got {type(parsed).__name__}",
                method=api_method,
                raw_text=raw_text[:500],
            )
        return parsed

    @staticmethod
    def _unwrap_response(api_method: str, data: dict[str, Any], http_status: int) -> Any:
        ok = data.get("ok") if "ok" in data else data.get("OK")
        if ok is True:
            if "result" not in data:
                raise SPlusDecodeError(
                    f"Missing 'result' key in successful {api_method} response",
                    method=api_method,
                )
            return data["result"]

        description = str(data.get("description") or f"HTTP {http_status}")
        error_code = data.get("error_code", http_status)
        retry_after: int | None = None
        if isinstance(data.get("parameters"), dict):
            params = ResponseParameters.model_validate(data["parameters"])
            retry_after = params.retry_after

        raise build_api_error(
            method=api_method,
            description=description,
            error_code=error_code if isinstance(error_code, int) else http_status,
            retry_after=retry_after,
            raw_response=data,
        )

    async def close(self) -> None:
        if self._session is not None and not self._session.closed:
            await self._session.close()
            logger.debug("Session closed")
