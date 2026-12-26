"""BaseMethod abstraction with automatic attach:// resolution for nested InputFiles."""

from __future__ import annotations

from typing import Any, ClassVar, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, TypeAdapter

from splusx.types.base import InputFile

T = TypeVar("T")


class BaseMethod(BaseModel, Generic[T]):
    """Base class for every Soroush Plus Bot API method.

    Automatically handles:
    - Omitting None fields
    - Extracting top-level InputFile fields into multipart `files`
    - Extracting nested InputFile fields (e.g., inside InputMedia or lists of InputMedia)
      and replacing them with `attach://<unique_key>` references in the JSON payload.
    """

    model_config = ConfigDict(
        arbitrary_types_allowed=True,
        populate_by_name=True,
    )

    __api_method__: ClassVar[str]
    __response_type__: ClassVar[Any]
    __adapter_cache__: ClassVar[dict[type[BaseMethod[Any]], TypeAdapter[Any]]] = {}

    def request_timeout(self, default_timeout: float) -> float:
        """Allow specific methods (like getUpdates long polling) to extend HTTP timeout."""
        return default_timeout

    def build_request_data(self) -> tuple[dict[str, Any], dict[str, InputFile]]:
        """Return (payload_dict, files_dict), resolving nested InputFiles via attach://."""
        payload: dict[str, Any] = {}
        files: dict[str, InputFile] = {}
        attach_counter = [0]

        for field_name in type(self).model_fields:
            value = getattr(self, field_name)
            if value is None:
                continue
            if isinstance(value, InputFile):
                files[field_name] = value
                continue
            payload[field_name] = self._normalize_value(value, files, attach_counter)

        return payload, files

    @classmethod
    def _normalize_value(
        cls,
        value: Any,
        files: dict[str, InputFile],
        attach_counter: list[int],
    ) -> Any:
        if isinstance(value, InputFile):
            attach_key = f"attach_file_{attach_counter[0]}"
            attach_counter[0] += 1
            files[attach_key] = value
            return f"attach://{attach_key}"
        if isinstance(value, BaseModel):
            out: dict[str, Any] = {}
            for name, field_info in type(value).model_fields.items():
                field_val = getattr(value, name)
                if field_val is None:
                    continue
                key = field_info.alias or name
                out[key] = cls._normalize_value(field_val, files, attach_counter)
            return out
        if isinstance(value, list):
            return [cls._normalize_value(item, files, attach_counter) for item in value]
        if isinstance(value, dict):
            return {
                k: cls._normalize_value(v, files, attach_counter)
                for k, v in value.items()
                if v is not None
            }
        return value

    @classmethod
    def parse_result(cls, raw: Any) -> T:
        """Validate and parse the 'result' field of a successful API response."""
        adapter = cls.__adapter_cache__.get(cls)
        if adapter is None:
            adapter = TypeAdapter(cls.__response_type__)
            cls.__adapter_cache__[cls] = adapter
        return adapter.validate_python(raw)  # type: ignore[no-any-return]
