"""Strictly typed JSON decorator specs.

Prevents the Python `isinstance(bool, int)` serialization bug where `False` is
encoded as raw string `"False"` and deserialized as a truthy non-empty string,
silently bypassing checks like `if not allow_override:`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from typing import Any, Callable, Dict, List, Optional, Tuple


class DecoratorSpecError(ValueError):
    """Raised when a decorator specification or attribute type is invalid."""


def _validate_json_value(value: Any, path: str = "root") -> Any:
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, list):
        return [_validate_json_value(v, f"{path}[{i}]") for i, v in enumerate(value)]
    if isinstance(value, dict):
        out: Dict[str, Any] = {}
        for k, v in value.items():
            if not isinstance(k, str):
                raise DecoratorSpecError(
                    f"Decorator attribute key at {path} must be str, got {type(k).__name__}"
                )
            out[k] = _validate_json_value(v, f"{path}.{k}")
        return out
    raise DecoratorSpecError(
        f"Decorator attribute at {path} must be JSON-compatible, got {type(value).__name__}"
    )


def serialize_spec(name: str, attributes: Dict[str, Any]) -> str:
    """Serialize a decorator name and typed attributes into a lossless JSON spec.

    Always preserves Python `bool` as JSON `true`/`false` (never `"True"`/`"False"`).
    """
    if not isinstance(name, str) or not name.isidentifier():
        raise DecoratorSpecError(f"Invalid decorator name: {name!r}")
    validated = _validate_json_value(attributes)
    payload = {"name": name, "attrs": validated}
    return json.dumps(payload, separators=(",", ":"), sort_keys=True)


def deserialize_spec(spec: str) -> Tuple[str, Dict[str, Any]]:
    """Parse a JSON decorator spec strictly, failing closed on invalid input."""
    if not isinstance(spec, str) or not spec:
        raise DecoratorSpecError("Decorator spec must be a non-empty JSON string")
    try:
        payload = json.loads(spec)
    except json.JSONDecodeError as exc:
        raise DecoratorSpecError(f"Malformed decorator spec JSON: {exc}") from exc
    if not isinstance(payload, dict) or set(payload.keys()) != {"name", "attrs"}:
        raise DecoratorSpecError("Decorator spec must contain exactly 'name' and 'attrs'")
    name = payload["name"]
    attrs = payload["attrs"]
    if not isinstance(name, str) or not name.isidentifier():
        raise DecoratorSpecError(f"Invalid decorator name in spec: {name!r}")
    if not isinstance(attrs, dict):
        raise DecoratorSpecError("Decorator 'attrs' must be a JSON object")
    return name, _validate_json_value(attrs)


@dataclass(frozen=True)
class DecoratorSpec:
    """Immutable base descriptor for a PulseFlow decorator."""

    name: str
    attrs: Dict[str, Any] = field(default_factory=dict)

    def to_spec(self) -> str:
        return serialize_spec(self.name, self.attrs)

    @classmethod
    def from_spec(cls, spec: str) -> "DecoratorSpec":
        name, attrs = deserialize_spec(spec)
        return cls(name=name, attrs=attrs)


@dataclass(frozen=True)
class SecretsSpec:
    """Secret reference specification (never embeds secret values in DAG specs)."""

    sources: Tuple[str, ...] = ()
    role_ref: Optional[str] = None
    allow_override: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.allow_override, bool):
            raise DecoratorSpecError(
                f"allow_override must be strictly bool, got {type(self.allow_override).__name__}"
            )
        for src in self.sources:
            if not isinstance(src, str) or not src:
                raise DecoratorSpecError(f"Invalid secret reference: {src!r}")

    def to_spec(self) -> str:
        return serialize_spec(
            "secrets",
            {
                "sources": list(self.sources),
                "role_ref": self.role_ref,
                "allow_override": self.allow_override,
            },
        )

    @classmethod
    def from_spec(cls, spec: str) -> "SecretsSpec":
        name, attrs = deserialize_spec(spec)
        if name != "secrets":
            raise DecoratorSpecError(f"Expected 'secrets' spec, got {name!r}")
        allow_override = attrs.get("allow_override", False)
        if not isinstance(allow_override, bool):
            raise DecoratorSpecError(
                "allow_override must deserialize as bool (fail closed)"
            )
        sources = attrs.get("sources", [])
        if not isinstance(sources, list):
            raise DecoratorSpecError("sources must be a list of secret IDs")
        return cls(
            sources=tuple(sources),
            role_ref=attrs.get("role_ref"),
            allow_override=allow_override,
        )


@dataclass(frozen=True)
class RetrySpec:
    times: int = 0
    backoff_seconds: float = 0.25

    def __post_init__(self) -> None:
        if isinstance(self.times, bool) or not isinstance(self.times, int) or self.times < 0:
            raise DecoratorSpecError("Retry 'times' must be a non-negative integer")
        if self.backoff_seconds < 0:
            raise DecoratorSpecError("Retry 'backoff_seconds' must be non-negative")


@dataclass(frozen=True)
class SandboxSpec:
    network_egress: bool = False
    read_only_root: bool = True
    allow_pickle: bool = False
    cpu: float = 1.0
    memory_mb: int = 1024

    def __post_init__(self) -> None:
        for flag_name in ("network_egress", "read_only_root", "allow_pickle"):
            val = getattr(self, flag_name)
            if not isinstance(val, bool):
                raise DecoratorSpecError(f"Sandbox flag {flag_name!r} must be bool")


@dataclass(frozen=True)
class CardSpec:
    title: str = "Step Report"
    kind: str = "telemetry"


@dataclass
class StepSpec:
    name: str
    fn: Callable[..., Any]
    stage: str = "core"
    next_steps: Tuple[str, ...] = ()
    description: str = ""
    decorators: List[DecoratorSpec] = field(default_factory=list)
    secrets: Optional[SecretsSpec] = None
    retry: RetrySpec = field(default_factory=RetrySpec)
    sandbox: SandboxSpec = field(default_factory=SandboxSpec)
    card: Optional[CardSpec] = None


def _ensure_meta(fn: Callable[..., Any]) -> Dict[str, Any]:
    meta = getattr(fn, "_pulseflow_meta", None)
    if meta is None:
        meta = {
            "decorators": [],
            "secrets": None,
            "retry": RetrySpec(),
            "sandbox": SandboxSpec(),
            "card": None,
        }
        setattr(fn, "_pulseflow_meta", meta)
    return meta


def secrets(
    sources: List[str],
    *,
    role_ref: Optional[str] = None,
    allow_override: bool = False,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    spec = SecretsSpec(
        sources=tuple(sources),
        role_ref=role_ref,
        allow_override=allow_override,
    )

    def wrapper(fn: Callable[..., Any]) -> Callable[..., Any]:
        meta = _ensure_meta(fn)
        meta["secrets"] = spec
        meta["decorators"].append(DecoratorSpec.from_spec(spec.to_spec()))
        return fn

    return wrapper


def retry(
    times: int = 2, *, backoff_seconds: float = 0.1
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    spec = RetrySpec(times=times, backoff_seconds=backoff_seconds)

    def wrapper(fn: Callable[..., Any]) -> Callable[..., Any]:
        meta = _ensure_meta(fn)
        meta["retry"] = spec
        meta["decorators"].append(
            DecoratorSpec(
                name="retry",
                attrs={"times": spec.times, "backoff_seconds": spec.backoff_seconds},
            )
        )
        return fn

    return wrapper


def sandbox(
    *,
    network_egress: bool = False,
    read_only_root: bool = True,
    allow_pickle: bool = False,
    cpu: float = 1.0,
    memory_mb: int = 1024,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    spec = SandboxSpec(
        network_egress=network_egress,
        read_only_root=read_only_root,
        allow_pickle=allow_pickle,
        cpu=cpu,
        memory_mb=memory_mb,
    )

    def wrapper(fn: Callable[..., Any]) -> Callable[..., Any]:
        meta = _ensure_meta(fn)
        meta["sandbox"] = spec
        meta["decorators"].append(
            DecoratorSpec(
                name="sandbox",
                attrs={
                    "network_egress": spec.network_egress,
                    "read_only_root": spec.read_only_root,
                    "allow_pickle": spec.allow_pickle,
                    "cpu": spec.cpu,
                    "memory_mb": spec.memory_mb,
                },
            )
        )
        return fn

    return wrapper


def card(
    title: str = "Step Report", *, kind: str = "telemetry"
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    spec = CardSpec(title=title, kind=kind)

    def wrapper(fn: Callable[..., Any]) -> Callable[..., Any]:
        meta = _ensure_meta(fn)
        meta["card"] = spec
        meta["decorators"].append(
            DecoratorSpec(name="card", attrs={"title": spec.title, "kind": spec.kind})
        )
        return fn

    return wrapper


def step(
    *,
    stage: str = "core",
    next_steps: Optional[List[str]] = None,
    description: str = "",
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    def wrapper(fn: Callable[..., Any]) -> Callable[..., Any]:
        meta = _ensure_meta(fn)
        meta["is_step"] = True
        meta["stage"] = stage
        meta["next_steps"] = tuple(next_steps or ())
        meta["description"] = description or (fn.__doc__ or "").strip().splitlines()[0] if (description or (fn.__doc__ or "").strip()) else ""
        return fn

    return wrapper
