from pathlib import Path

import pytest
from pydantic import ValidationError

from token_tide.balance.config import (
    DEFAULT_PROVIDER_ORDER,
    OpenCodeProviderSettings,
    ProviderSettings,
    ProvidersSettings,
)
from token_tide.config import (
    ConfigurationError,
    load_settings,
)
from token_tide.token_usage.config import TokenUsageSettings


def provider_configuration(**overrides: object) -> dict[str, object]:
    configuration: dict[str, object] = {
        "openrouter": {
            "enabled": False,
            "api-key": "",
            "base-url": "https://openrouter.ai",
        },
        "deepseek": {
            "enabled": False,
            "api-key": "",
            "base-url": "https://api.deepseek.com",
        },
        "siliconflow": {
            "enabled": False,
            "api-key": "",
            "base-url": "https://api.siliconflow.com",
        },
        "xai": {
            "enabled": False,
            "api-key": "",
            "base-url": "https://management-api.x.ai",
            "team-id": "",
        },
    }
    configuration.update(overrides)
    return configuration


def test_provider_order_defaults_to_existing_order() -> None:
    settings = ProvidersSettings.model_validate(provider_configuration())

    assert settings.order == list(DEFAULT_PROVIDER_ORDER)


def test_provider_order_accepts_partial_custom_order() -> None:
    settings = ProvidersSettings.model_validate(
        provider_configuration(order=["opencode", "xai"])
    )

    assert settings.order == ["opencode", "xai"]


@pytest.mark.parametrize(
    "order",
    [
        ["opencode", "opencode"],
        ["opencode", "unknown"],
    ],
)
def test_provider_order_rejects_duplicates_and_unknown_names(
    order: list[str],
) -> None:
    with pytest.raises(ValidationError):
        ProvidersSettings.model_validate(provider_configuration(order=order))


def test_enabled_provider_requires_api_key(tmp_path: Path) -> None:
    path = tmp_path / "application-test.yaml"
    path.write_text(
        """
server:
  host: 127.0.0.1
  port: 8800
database:
  url: mysql+pymysql://user:pass@localhost/token_tide
http:
  timeout-seconds: 10
token-usage:
  auth-token: test-token
refresh:
  cron: "0 * * * *"
  timezone: UTC
providers:
  openrouter:
    enabled: true
    api-key: ""
    base-url: https://openrouter.ai
  deepseek:
    enabled: false
    api-key: ""
    base-url: https://api.deepseek.com
  siliconflow:
    enabled: false
    api-key: ""
    base-url: https://api.siliconflow.com
  xai:
    enabled: false
    api-key: ""
    base-url: https://management-api.x.ai
    team-id: ""
  opencode:
    enabled: false
    auth-cookie: ""
    workspace-id: ""
    base-url: https://opencode.ai
""",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError):
        load_settings(path)


def test_configuration_without_opencode_defaults_to_disabled(tmp_path: Path) -> None:
    path = tmp_path / "application-test.yaml"
    path.write_text(
        """
server:
  host: 127.0.0.1
  port: 8800
database:
  url: mysql+pymysql://user:pass@localhost/token_tide
http:
  timeout-seconds: 10
token-usage:
  auth-token: test-token
refresh:
  cron: "0 * * * *"
  timezone: UTC
providers:
  openrouter:
    enabled: false
    api-key: ""
    base-url: https://openrouter.ai
  deepseek:
    enabled: false
    api-key: ""
    base-url: https://api.deepseek.com
  siliconflow:
    enabled: false
    api-key: ""
    base-url: https://api.siliconflow.com
  xai:
    enabled: false
    api-key: ""
    base-url: https://management-api.x.ai
    team-id: ""
""",
        encoding="utf-8",
    )

    settings = load_settings(path)

    assert settings.providers.opencode.enabled is False
    assert settings.providers.opencode.base_url == "https://opencode.ai"


def test_configuration_requires_token_usage_auth_token(tmp_path: Path) -> None:
    path = tmp_path / "application-test.yaml"
    path.write_text(
        """
server:
  host: 127.0.0.1
  port: 8800
database:
  url: sqlite+pysqlite://
http:
  timeout-seconds: 10
refresh:
  cron: "0 * * * *"
  timezone: UTC
providers:
  openrouter:
    enabled: false
    api-key: ""
    base-url: https://openrouter.ai
  deepseek:
    enabled: false
    api-key: ""
    base-url: https://api.deepseek.com
  siliconflow:
    enabled: false
    api-key: ""
    base-url: https://api.siliconflow.com
  xai:
    enabled: false
    api-key: ""
    base-url: https://management-api.x.ai
    team-id: ""
""",
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError):
        load_settings(path)


def test_token_usage_auth_token_must_not_be_empty() -> None:
    with pytest.raises(ValidationError):
        TokenUsageSettings.model_validate({"auth-token": ""})


def test_token_usage_model_mapping_defaults_to_empty() -> None:
    settings = TokenUsageSettings.model_validate({"auth-token": "test-token"})

    assert settings.model_mapping == {}


def test_token_usage_model_mapping_accepts_aliases_with_shared_target() -> None:
    settings = TokenUsageSettings.model_validate(
        {
            "auth-token": "test-token",
            "model-mapping": {
                "anthropic/Claude-Sonnet-4": "claude-sonnet-4",
                "Claude-Sonnet-4": "claude-sonnet-4",
            },
        }
    )

    assert settings.model_mapping == {
        "anthropic/Claude-Sonnet-4": "claude-sonnet-4",
        "Claude-Sonnet-4": "claude-sonnet-4",
    }


@pytest.mark.parametrize(
    "model_mapping",
    [
        {"": "gpt-5"},
        {"   ": "gpt-5"},
        {"GPT-5": ""},
        {"GPT-5": "   "},
    ],
)
def test_token_usage_model_mapping_rejects_empty_names(
    model_mapping: dict[str, str],
) -> None:
    with pytest.raises(ValidationError):
        TokenUsageSettings.model_validate(
            {
                "auth-token": "test-token",
                "model-mapping": model_mapping,
            }
        )


def test_provider_proxy_url_accepts_http_proxy() -> None:
    settings = ProviderSettings.model_validate(
        {
            "enabled": True,
            "api-key": "secret",
            "base-url": "https://management-api.x.ai",
            "proxy-url": "http://127.0.0.1:3128",
        }
    )

    assert str(settings.proxy_url) == "http://127.0.0.1:3128/"


def test_provider_proxy_url_rejects_non_http_scheme() -> None:
    with pytest.raises(ValidationError):
        ProviderSettings.model_validate(
            {
                "enabled": True,
                "api-key": "secret",
                "base-url": "https://management-api.x.ai",
                "proxy-url": "socks5://127.0.0.1:1080",
            }
        )


def test_enabled_opencode_extracts_auth_cookie_from_cookie_header() -> None:
    settings = OpenCodeProviderSettings.model_validate(
        {
            "enabled": True,
            "auth-cookie": "theme=dark; auth=secret; another=value",
            "workspace-id": "wrk_01EXAMPLE",
            "base-url": "https://opencode.ai",
        }
    )

    assert settings.auth_cookie.get_secret_value() == "auth=secret"


def test_enabled_opencode_accepts_raw_cookie_value() -> None:
    settings = OpenCodeProviderSettings.model_validate(
        {
            "enabled": True,
            "auth-cookie": "session-secret",
            "workspace-id": "wrk_01EXAMPLE",
            "base-url": "https://opencode.ai",
        }
    )

    assert settings.auth_cookie.get_secret_value() == "auth=session-secret"


def test_enabled_opencode_rejects_non_opencode_base_url() -> None:
    with pytest.raises(ValidationError):
        OpenCodeProviderSettings.model_validate(
            {
                "enabled": True,
                "auth-cookie": "auth=secret",
                "workspace-id": "wrk_01EXAMPLE",
                "base-url": "https://example.com",
            }
        )


def test_enabled_opencode_accepts_host_auth_cookie() -> None:
    settings = OpenCodeProviderSettings.model_validate(
        {
            "enabled": True,
            "auth-cookie": "__Host-auth=secret",
            "workspace-id": "wrk_01EXAMPLE",
            "base-url": "https://opencode.ai",
        }
    )

    assert settings.workspace_id == "wrk_01EXAMPLE"
