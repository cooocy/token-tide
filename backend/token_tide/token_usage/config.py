from pydantic import Field, SecretStr, field_validator

from token_tide.configuration import ConfigurationModel


class TokenUsageSettings(ConfigurationModel):
    auth_token: SecretStr
    model_mapping: dict[str, str] = Field(default_factory=dict)

    @field_validator("auth_token")
    @classmethod
    def validate_auth_token(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value():
            raise ValueError("auth-token must not be empty")
        return value

    @field_validator("model_mapping")
    @classmethod
    def validate_model_mapping(cls, value: dict[str, str]) -> dict[str, str]:
        if any(not alias.strip() for alias in value):
            raise ValueError("model-mapping aliases must not be empty")
        if any(not model.strip() for model in value.values()):
            raise ValueError("model-mapping targets must not be empty")
        return value
