import pytest

from token_tide.token_usage.normalization import (
    map_model_name,
    normalize_model_name,
)


@pytest.mark.parametrize(
    ("model", "expected"),
    [
        ("gpt-5", "gpt-5"),
        ("GPT-5", "gpt-5"),
        ("claude-sonnet-4-20250514", "claude-sonnet-4"),
        ("anthropic/claude-sonnet-4", "claude-sonnet-4"),
        ("Claude-Sonnet-4", "claude-sonnet-4"),
        ("anthropic/Claude-Sonnet-4-20250514", "claude-sonnet-4"),
        ("glm-5.2", "glm-5.2"),
        ("deepseek-v4-flash", "deepseek-v4-flash"),
        ("pi-internal", "pi-internal"),
        ("  gpt-5  ", "gpt-5"),
    ],
)
def test_normalize_model_name_handles_provider_variants(
    model: str,
    expected: str,
) -> None:
    assert normalize_model_name(model) == expected


def test_normalize_model_name_is_idempotent() -> None:
    once = normalize_model_name("anthropic/Claude-Sonnet-4-20250514")
    assert normalize_model_name(once) == once


def test_normalize_model_name_preserves_name_after_trailing_slash() -> None:
    assert normalize_model_name("anthropic/") == "anthropic"


def test_normalize_model_name_takes_segment_after_last_separator() -> None:
    assert normalize_model_name("openrouter/anthropic/claude-sonnet-4") == (
        "claude-sonnet-4"
    )


def test_map_model_name_uses_exact_non_recursive_mapping() -> None:
    mapping = {
        "GPT-5": "gpt-5",
        "gpt-5": "canonical-gpt-5",
    }

    assert map_model_name("GPT-5", mapping) == "gpt-5"
    assert map_model_name(" gpt-5 ", mapping) == " gpt-5 "
    assert map_model_name("Gpt-5", mapping) == "Gpt-5"
