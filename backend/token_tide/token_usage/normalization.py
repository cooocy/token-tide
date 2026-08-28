import re
from collections.abc import Mapping

_DATE_SUFFIX = re.compile(r"-\d{8}$")

_PROVIDER_SEPARATOR = "/"


def normalize_model_name(model: str) -> str:
    """Return the legacy stored model name used by the 202608271242 migration."""
    name = model.strip()
    segments = [segment for segment in name.split(_PROVIDER_SEPARATOR) if segment.strip()]
    name = segments[-1].strip() if segments else name
    name = name.lower()
    name = _DATE_SUFFIX.sub("", name)
    return name.strip()


def map_model_name(model: str, model_mapping: Mapping[str, str]) -> str:
    """Map an exact raw model name for query output without changing stored data."""
    return model_mapping.get(model, model)
