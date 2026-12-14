"""Private request history and explicitly shared, parameterized JSON monitors."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime
from typing import Any, Literal, Self
from urllib.parse import parse_qsl, unquote_plus, urlsplit
from uuid import uuid4

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, model_validator

from starwatch_core.constants import EXTRACT_RULE_MAX_COUNT
from starwatch_core.debugging import DebugLibrary
from starwatch_core.extractors import jsonpath_extractor
from starwatch_core.schemas import ExtractRule, RequestSpec

_PRIVATE = re.compile(
    r"auth|cookie|token|passw|passwd|pwd|secret|signature|session|csrf|xsrf|credential|"
    r"api[-_]?key|access[-_]?key|^key$|^sig(n)?$|^sid$|^sessdata$|^w_rid$",
    re.I,
)


def _has_secret(value: Any) -> bool:
    if isinstance(value, dict):
        return any(_PRIVATE.search(k) or _has_secret(v) for k, v in value.items())
    if isinstance(value, list):
        return any(_has_secret(v) for v in value)
    return False


def private_copy(spec: RequestSpec) -> RequestSpec:
    """Drop common credentials before automatic persistence. Preserve untouched query bytes."""
    parts = urlsplit(str(spec.url))
    query = "&".join(
        part
        for part in parts.query.split("&")
        if not _PRIVATE.search(unquote_plus(part.partition("=")[0]))
    )
    safe_url = parts._replace(netloc=parts.netloc.split("@")[-1], query=query, fragment="")
    raw = spec.raw_body
    if raw:
        try:
            if _has_secret(json.loads(raw)):
                raw = None
        except ValueError, RecursionError:
            if any(_PRIVATE.search(k) for k, _ in parse_qsl(raw, keep_blank_values=True)):
                raw = None
    return spec.model_copy(
        update={
            "url": AnyHttpUrl(safe_url.geturl()),
            "cookies": {},
            "headers": {
                k: v
                for k, v in spec.headers.items()
                if not _PRIVATE.search(k) and not (k.lower() == "referer" and "?" in v)
            },
            "query": {k: v for k, v in spec.query.items() if not _PRIVATE.search(k)},
            "form_body": None if _has_secret(spec.form_body) else spec.form_body,
            "json_body": None if _has_secret(spec.json_body) else spec.json_body,
            "raw_body": raw,
        }
    )


class HistoryEntry(BaseModel):
    """One distinct request belonging to the current user."""

    id: str
    request: RequestSpec
    libraries: list[DebugLibrary]
    saved_at: datetime
    redacted: bool


def history_entry(
    owner: str | None, spec: RequestSpec, libraries: list[DebugLibrary]
) -> HistoryEntry:
    """Canonicalize maps and library selection, preserving duplicate URL and form parameters."""
    data = spec.model_dump(mode="json")
    data["headers"] = {k.lower(): v for k, v in spec.headers.items()}
    key = json.dumps([owner, data, sorted(libraries)], sort_keys=True)
    safe = private_copy(spec)
    return HistoryEntry(
        id=hashlib.sha256(key.encode()).hexdigest(),
        request=safe,
        libraries=libraries,
        saved_at=datetime.now(UTC),
        redacted=safe != spec,
    )


class TemplateInput(BaseModel):
    """An explicit allowlist: no author request, response, credentials or parameter values."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=80)
    endpoint: AnyHttpUrl
    parameter: str = Field(pattern=r"^[a-zA-Z0-9_.-]{1,64}$")
    label: str = Field(min_length=1, max_length=50)
    library: DebugLibrary = "requests"
    rules: list[ExtractRule] = Field(min_length=1, max_length=EXTRACT_RULE_MAX_COUNT)

    @model_validator(mode="after")
    def check_template(self) -> Self:
        """Allow only a clean public endpoint and explicit JSONPath rules."""
        url = self.endpoint
        if (
            url.username
            or url.password
            or url.query
            or url.fragment
            or url.scheme != "https"
            or _PRIVATE.search(self.parameter)
        ):
            raise ValueError("模板需要不含认证信息、查询参数和片段的 HTTPS 地址以及公开参数名")
        if len({rule.name for rule in self.rules}) != len(self.rules):
            raise ValueError("字段名不能重复")
        for rule in self.rules:
            if rule.kind != "jsonpath" or rule.attribute:
                raise ValueError("模板仅支持 JSONPath 提取")
            try:
                jsonpath_extractor.validate(rule)
            except Exception as exc:
                raise ValueError("JSONPath 无效") from exc
        return self


class MonitorTemplate(TemplateInput):
    """Link-shared template, revocable by its owner."""

    id: str = Field(default_factory=lambda: uuid4().hex)
    saved_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


Collection = Literal["history", "templates"]
SavedItem = HistoryEntry | MonitorTemplate


def load_item(collection: Collection, data: str) -> SavedItem:
    """Load an item without exposing database-internal fields."""
    if collection == "history":
        return HistoryEntry.model_validate_json(data)
    return MonitorTemplate.model_validate_json(data)
