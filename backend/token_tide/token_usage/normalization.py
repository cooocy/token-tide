import re

_DATE_SUFFIX = re.compile(r"-\d{8}$")

_PROVIDER_SEPARATOR = "/"


def normalize_model_name(model: str) -> str:
    name = model.strip()
    segments = [segment for segment in name.split(_PROVIDER_SEPARATOR) if segment.strip()]
    name = segments[-1].strip() if segments else name
    name = name.lower()
    name = _DATE_SUFFIX.sub("", name)
    return name.strip()
