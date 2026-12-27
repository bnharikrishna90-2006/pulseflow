"""Safe configuration lookup without eval() (CWE-94 / CWE-95).

Replaces string-concatenated expression evaluation with pure structured
key/index traversal and blocks dunder/private attribute traversal.
"""

from __future__ import annotations

from collections.abc import Mapping
import copy
from typing import Any, Dict, Iterable, List, Sequence, Union


class ConfigLookupError(ValueError):
    """Raised when a configuration path is invalid, unsafe, or missing."""


class ConfigSecurityError(ConfigLookupError):
    """Raised when a configuration path attempts private/dunder traversal."""


def _validate_segment(segment: Union[str, int]) -> Union[str, int]:
    if isinstance(segment, bool):
        raise ConfigSecurityError("Boolean is not a valid configuration path segment")
    if isinstance(segment, int):
        if segment < 0:
            raise ConfigSecurityError("Negative indices are not permitted in config paths")
        return segment
    if not isinstance(segment, str) or not segment:
        raise ConfigLookupError(f"Invalid config path segment: {segment!r}")
    if segment.startswith("__") or segment.startswith("_"):
        raise ConfigSecurityError(
            f"Private or dunder config segment blocked: {segment!r}"
        )
    if "\x00" in segment:
        raise ConfigSecurityError("Null byte in config path segment")
    return segment


class ConfigValue:
    """Immutable, read-only configuration container supporting safe lookups."""

    __slots__ = ("_data",)

    def __init__(self, data: Any) -> None:
        object.__setattr__(self, "_data", _freeze(data))

    def __setattr__(self, name: str, value: Any) -> None:
        raise ConfigLookupError("ConfigValue objects are immutable")

    def __delattr__(self, name: str) -> None:
        raise ConfigLookupError("ConfigValue objects are immutable")

    def get(
        self, path: Union[str, Sequence[Union[str, int]]], default: Any = None
    ) -> Any:
        """Safely retrieve a nested value by dotted string or explicit segment list."""
        try:
            return resolve_path(self._data, path)
        except ConfigSecurityError:
            raise
        except ConfigLookupError:
            return default

    def select(self, path: Union[str, Sequence[Union[str, int]]]) -> Any:
        """Safely retrieve a nested value, raising ConfigLookupError if absent."""
        return resolve_path(self._data, path)

    def __getitem__(self, key: Union[str, int]) -> Any:
        _validate_segment(key)
        if isinstance(self._data, Mapping):
            if key not in self._data:
                raise ConfigLookupError(f"Missing config key: {key!r}")
            return self._data[key]
        if isinstance(self._data, tuple) and isinstance(key, int):
            if key >= len(self._data):
                raise ConfigLookupError(f"Config list index out of range: {key}")
            return self._data[key]
        raise ConfigLookupError(
            f"Cannot index config value of type {type(self._data).__name__}"
        )

    def __getattr__(self, name: str) -> Any:
        return self[name]

    def to_dict(self) -> Any:
        """Return a deep mutable copy of the underlying plain data."""
        return _thaw(self._data)

    def keys(self) -> Iterable[Any]:
        if isinstance(self._data, Mapping):
            return self._data.keys()
        raise ConfigLookupError("ConfigValue is not a mapping")

    def __contains__(self, item: object) -> bool:
        return isinstance(self._data, Mapping) and item in self._data

    def __repr__(self) -> str:
        return f"ConfigValue({self._data!r})"


def _freeze(obj: Any) -> Any:
    if isinstance(obj, ConfigValue):
        return obj._data
    if isinstance(obj, Mapping):
        return {k: _freeze(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return tuple(_freeze(x) for x in obj)
    if obj is None or isinstance(obj, (str, int, float, bool)):
        return obj
    raise ConfigLookupError(
        f"Unsupported config data type: {type(obj).__name__} (JSON types only)"
    )


def _thaw(obj: Any) -> Any:
    if isinstance(obj, Mapping):
        return {k: _thaw(v) for k, v in obj.items()}
    if isinstance(obj, tuple):
        return [_thaw(x) for x in obj]
    return copy.deepcopy(obj)


def resolve_path(
    root: Union[Mapping[str, Any], ConfigValue, Sequence[Any]],
    path: Union[str, Sequence[Union[str, int]]],
) -> Any:
    """Resolve a dynamic configuration path purely via data lookup (never eval()).

    Even when a key segment itself comes from another untrusted JSON config file,
    it is treated strictly as a literal dictionary key or non-negative index.
    """
    current: Any = root._data if isinstance(root, ConfigValue) else root
    if isinstance(path, str):
        if not path:
            raise ConfigLookupError("Config path cannot be empty")
        segments: Sequence[Union[str, int]] = path.split(".")
    elif isinstance(path, (list, tuple)):
        segments = path
    else:
        raise ConfigLookupError(
            f"Config path must be a string or sequence, got {type(path).__name__}"
        )

    for raw_seg in segments:
        seg = _validate_segment(raw_seg)
        if isinstance(current, Mapping):
            if seg not in current:
                raise ConfigLookupError(f"Key {seg!r} not found in config")
            current = current[seg]
        elif isinstance(current, (list, tuple)):
            if isinstance(seg, str):
                if not seg.isdigit():
                    raise ConfigLookupError(
                        f"Expected non-negative integer index, got {seg!r}"
                    )
                idx = int(seg)
            else:
                idx = seg
            if idx < 0 or idx >= len(current):
                raise ConfigLookupError(f"Index {idx} out of range in config")
            current = current[idx]
        else:
            raise ConfigLookupError(
                f"Cannot traverse segment {seg!r} on {type(current).__name__}"
            )
    return _thaw(current)
