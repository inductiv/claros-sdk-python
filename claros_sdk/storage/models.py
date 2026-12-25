from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

StorageSyncState = Literal[
    "idle",
    "enqueued",
    "syncing",
    "synced",
    "failed",
]

StorageSyncStage = Literal["bronze", "silver", "matching"]


class StorageSyncStatus(BaseModel):
    """Sync status payload stored in ClarOS storage_assets.sync_status."""

    model_config = ConfigDict(extra="allow")

    asset_id: str
    status: StorageSyncState
    stage: StorageSyncStage | None = None
    message: str | None = None
    workflow_id: str | None = None
    idempotency_key: str | None = None
    last_synced_at: str | None = None
    manual_sync_available_at: str | None = None
    error_code: str | None = None
    error: str | None = None
    updated_at: str

    @field_validator("asset_id")
    @classmethod
    def _validate_non_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must not be empty")
        return value

    @field_validator(
        "last_synced_at",
        "manual_sync_available_at",
        "updated_at",
    )
    @classmethod
    def _validate_iso_timestamp(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
        parsed = datetime.fromisoformat(normalized)
        if parsed.tzinfo is None:
            raise ValueError("must include timezone offset or 'Z'")
        return value


class StorageAsset(BaseModel):
    """Metadata record for a tenant storage asset."""

    model_config = ConfigDict(extra="allow")

    type: Literal["file"] = "file"
    id: str
    tenant_id: str
    user_id: str | None = None
    category: str = "general"
    subfolder: str | None = None
    file_name: str
    content_type: str = "application/octet-stream"
    file_size_bytes: int = 0
    bucket_name: str = ""
    file_key: str = ""
    checksum: str | None = None
    sync_status: StorageSyncStatus | dict[str, Any] | None = None
    created_at: datetime | str | None = None
    updated_at: datetime | str | None = None

    @classmethod
    def from_api_response(cls, data: dict[str, Any]) -> StorageAsset:
        payload = data.get("payload", data) if isinstance(data, dict) else data
        return cls.model_validate(payload)


class PresignedURLResponse(BaseModel):
    """Time-limited pre-signed download URL response."""

    model_config = ConfigDict(extra="allow")

    id: str
    download_url: str
    expires_at: datetime | str | None = None
    expires_in: int = 0

    @classmethod
    def from_api_response(cls, data: dict[str, Any]) -> PresignedURLResponse:
        payload = data.get("payload", data) if isinstance(data, dict) else data
        return cls.model_validate(payload)


class StoragePaginationMeta(BaseModel):
    """Pagination metadata returned on list files responses."""

    model_config = ConfigDict(extra="allow")

    total: int = 0
    has_next: bool = False
    page: int = 1
    limit: int = 20


class StorageFolder(BaseModel):
    """Folder entry returned when listing tenant storage contents."""

    model_config = ConfigDict(extra="allow")

    type: Literal["folder"] = "folder"
    folder_name: str
    subfolder: str


class StorageAssetListResponse(BaseModel):
    """Paginated list of tenant storage folders and assets."""

    model_config = ConfigDict(extra="allow")

    items: list[StorageAsset | StorageFolder] = Field(default_factory=list)
    meta: StoragePaginationMeta = Field(default_factory=StoragePaginationMeta)

    @classmethod
    def from_api_response(cls, data: dict[str, Any]) -> StorageAssetListResponse:
        raw_items = data.get("payload", []) if isinstance(data, dict) else []
        raw_meta = data.get("meta", {}) if isinstance(data, dict) else {}
        items: list[StorageAsset | StorageFolder] = [
            StorageFolder.model_validate(item)
            if isinstance(item, dict) and item.get("type") == "folder"
            else StorageAsset.model_validate(item)
            for item in (raw_items or [])
        ]
        return cls(
            items=items,
            meta=StoragePaginationMeta.model_validate(raw_meta or {}),
        )
