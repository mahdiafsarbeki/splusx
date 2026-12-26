"""Modular Router with decorator registration, filters, DI, and sub-routers."""

from __future__ import annotations

import inspect
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from splusx.logging import get_logger
from splusx.runtime.filters import CustomFilter, Event, Filter
from splusx.runtime.middleware import BaseMiddleware, NextHandler
from splusx.types.update import Update

HandlerFunc = Callable[..., Awaitable[Any]]
ErrorHandlerFunc = Callable[..., Awaitable[Any]]

logger = get_logger("runtime.router")


@dataclass(slots=True)
class _HandlerEntry:
    callback: HandlerFunc
    filters: tuple[Filter, ...]
    param_names: tuple[str, ...]
    accepts_var_kwargs: bool


def _coerce_filter(item: Filter | Callable[[Event], Any]) -> Filter:
    if isinstance(item, Filter):
        return item
    return CustomFilter(item)


def _inspect_handler(func: HandlerFunc) -> tuple[tuple[str, ...], bool]:
    sig = inspect.signature(func)
    names: list[str] = []
    has_var_kw = False
    for idx, (name, param) in enumerate(sig.parameters.items()):
        if idx == 0 and param.kind in (
            inspect.Parameter.POSITIONAL_ONLY,
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
        ):
            continue
        if param.kind == inspect.Parameter.VAR_KEYWORD:
            has_var_kw = True
        elif param.kind in (
            inspect.Parameter.POSITIONAL_OR_KEYWORD,
            inspect.Parameter.KEYWORD_ONLY,
        ):
            names.append(name)
    return tuple(names), has_var_kw


async def _invoke_with_di(
    entry: _HandlerEntry,
    primary_arg: Any,
    data: dict[str, Any],
) -> Any:
    if entry.accepts_var_kwargs:
        return await entry.callback(primary_arg, **data)
    kwargs = {name: data[name] for name in entry.param_names if name in data}
    return await entry.callback(primary_arg, **kwargs)


class Router:
    """Modular container for message, edited_message, callback_query, and error handlers."""

    def __init__(self, name: str | None = None) -> None:
        self.name = name or f"router_{id(self)}"
        self._handlers: dict[str, list[_HandlerEntry]] = {
            "message": [],
            "edited_message": [],
            "callback_query": [],
        }
        self._error_handlers: list[_HandlerEntry] = []
        self._middlewares: list[BaseMiddleware] = []
        self._sub_routers: list[Router] = []

    def include_router(self, router: Router) -> Router:
        """Attach a child Router to build modular feature modules."""
        if router is self:
            raise ValueError("Cannot include a router into itself")
        self._sub_routers.append(router)
        return router

    def middleware(self, mw: BaseMiddleware) -> BaseMiddleware:
        """Register a middleware on this router."""
        self._middlewares.append(mw)
        return mw

    def _register(
        self,
        event_kind: str,
        filters: tuple[Filter | Callable[[Event], Any], ...],
    ) -> Callable[[HandlerFunc], HandlerFunc]:
        coerced = tuple(_coerce_filter(f) for f in filters)

        def decorator(func: HandlerFunc) -> HandlerFunc:
            param_names, has_var_kw = _inspect_handler(func)
            self._handlers[event_kind].append(
                _HandlerEntry(
                    callback=func,
                    filters=coerced,
                    param_names=param_names,
                    accepts_var_kwargs=has_var_kw,
                )
            )
            return func

        return decorator

    def message(
        self,
        *filters: Filter | Callable[[Event], Any],
    ) -> Callable[[HandlerFunc], HandlerFunc]:
        """Register a handler for incoming `Update.message` events."""
        return self._register("message", filters)

    def edited_message(
        self,
        *filters: Filter | Callable[[Event], Any],
    ) -> Callable[[HandlerFunc], HandlerFunc]:
        """Register a handler for `Update.edited_message` events."""
        return self._register("edited_message", filters)

    def callback_query(
        self,
        *filters: Filter | Callable[[Event], Any],
    ) -> Callable[[HandlerFunc], HandlerFunc]:
        """Alias for `callback()` — register a handler for `Update.callback_query` events."""
        return self._register("callback_query", filters)

    def callback(
        self,
        *filters: Filter | Callable[[Event], Any],
    ) -> Callable[[HandlerFunc], HandlerFunc]:
        """Register a handler for `Update.callback_query` events."""
        return self._register("callback_query", filters)

    def error(self) -> Callable[[ErrorHandlerFunc], ErrorHandlerFunc]:
        """Register an exception handler `(exception, update=..., bot=..., state=...)`."""

        def decorator(func: ErrorHandlerFunc) -> ErrorHandlerFunc:
            param_names, has_var_kw = _inspect_handler(func)
            self._error_handlers.append(
                _HandlerEntry(
                    callback=func,
                    filters=(),
                    param_names=param_names,
                    accepts_var_kwargs=has_var_kw,
                )
            )
            return func

        return decorator

    async def _propagate(self, update: Update, data: dict[str, Any]) -> tuple[bool, Any]:
        """Run this router's middlewares -> own handlers -> sub-routers."""

        async def _dispatch(upd: Update, ctx: dict[str, Any]) -> tuple[bool, Any]:
            event_kind = upd.event_type
            event_obj: Event | None = getattr(upd, event_kind, None) if event_kind in self._handlers else None

            if event_obj is not None:
                for entry in self._handlers[event_kind]:
                    matched = True
                    for flt in entry.filters:
                        if not await flt.check(event_obj, ctx):
                            matched = False
                            break
                    if matched:
                        result = await _invoke_with_di(entry, event_obj, ctx)
                        return True, result

            for sub in self._sub_routers:
                handled, result = await sub._propagate(upd, ctx)
                if handled:
                    return True, result

            return False, None

        call_chain: NextHandler = _dispatch
        for mw in reversed(self._middlewares):
            prev = call_chain

            async def _wrapped(
                upd: Update,
                ctx: dict[str, Any],
                _mw: BaseMiddleware = mw,
                _next: NextHandler = prev,
            ) -> Any:
                return await _mw(_next, upd, ctx)

            call_chain = _wrapped

        try:
            outcome = await call_chain(update, data)
            if isinstance(outcome, tuple) and len(outcome) == 2 and isinstance(outcome[0], bool):
                return outcome
            return True, outcome
        except Exception as exc:
            if self._error_handlers:
                for err_entry in self._error_handlers:
                    await _invoke_with_di(err_entry, exc, data)
                return True, None
            raise
