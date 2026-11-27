from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator


class AuthConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scheme: Literal["bearer", "basic", "api_key"] = "bearer"
    token: str | None = None
    username: str | None = None
    password: str | None = None
    api_key_name: str = "X-API-Key"
    api_key_in: Literal["header", "query"] = "header"

    @model_validator(mode="after")
    def validate_credentials(self) -> "AuthConfig":
        if self.scheme == "bearer" and not self.token:
            raise ValueError("Bearer authentication requires a token")
        if self.scheme == "api_key" and not self.token:
            raise ValueError("API key authentication requires a token")
        if self.scheme == "basic" and (self.username is None or self.password is None):
            raise ValueError("Basic authentication requires a username and password")
        return self


class SyncRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str = Field(min_length=1, max_length=100)
    source_api_url: HttpUrl
    auth: AuthConfig | None = None


class MappingSuggestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    email: str | None = None
    company: str | None = None
    created_at: str | None = None

    def validate_source_fields(self, source_fields: set[str]) -> "MappingSuggestion":
        required_fields = ("id", "name")
        for target_field in required_fields:
            source_field = getattr(self, target_field)
            if source_field not in source_fields:
                raise ValueError(
                    f"Mapping refers to unknown source field for {target_field}: "
                    f"{source_field}"
                )

        for target_field in ("email", "company", "created_at"):
            source_field = getattr(self, target_field)
            if source_field is not None and source_field not in source_fields:
                setattr(self, target_field, None)
        return self


class StandardRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    email: str | None = None
    company: str | None = None
    created_at: str | None = None


class SyncResponse(BaseModel):
    source: str
    records_synced: int
    mapping_status: Literal["validated"]
    error_category: None = None
    sync_status: Literal["success"]
