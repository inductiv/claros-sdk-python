from __future__ import annotations

import json
import httpx
import pytest

from claros_sdk import ClarOSClient, StorageAsset, StorageFolder, StorageSyncStatus


@pytest.mark.asyncio
async def test_storage_endpoints() -> None:
    file_id = "11111111-2222-3333-4444-555555555555"
    tenant_id = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"

    asset_payload = {
        "id": file_id,
        "tenant_id": tenant_id,
        "category": "data",
        "file_name": "report.csv",
        "content_type": "text/csv",
        "file_size_bytes": 11,
        "bucket_name": "claros-assets",
        "file_key": f"{tenant_id}/data/{file_id}/report.csv",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if request.method == "POST" and path == "/api/v1/platform/storage/upload":
            assert request.headers.get("X-Tenant-ID") == tenant_id
            return httpx.Response(201, json={"payload": asset_payload})

        if request.method == "GET" and path == "/api/v1/platform/storage/files":
            assert request.url.params.get("category") == "data"
            return httpx.Response(
                200,
                json={
                    "payload": [asset_payload],
                    "meta": {"total": 1, "has_next": False, "page": 1, "limit": 20},
                },
            )

        if request.method == "GET" and path == f"/api/v1/platform/storage/files/{file_id}/metadata":
            return httpx.Response(200, json={"payload": asset_payload})

        if request.method == "GET" and path == f"/api/v1/platform/storage/files/{file_id}":
            if request.url.params.get("presign") == "true":
                return httpx.Response(
                    200,
                    json={
                        "payload": {
                            "id": file_id,
                            "download_url": "https://s3.inductiv.dev/claros-assets/key?sig=123",
                            "expires_in": 900,
                        }
                    },
                )
            return httpx.Response(200, content=b"hello,world")

        if request.method == "GET" and path == f"/api/v1/platform/storage/files/{file_id}/stream":
            if request.headers.get("Range") == "bytes=0-4":
                return httpx.Response(
                    206,
                    content=b"hello",
                    headers={"Content-Range": "bytes 0-4/11"},
                )
            return httpx.Response(200, content=b"hello,world")

        if request.method == "DELETE" and path == f"/api/v1/platform/storage/files/{file_id}":
            return httpx.Response(200, json={"message": "File deleted successfully"})

        return httpx.Response(404, text=f"Unhandled {request.method} {path}")

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as http_client:
        client = ClarOSClient(
            base_url="https://api.claros.ai",
            httpx_client=http_client,
            tenant_id=tenant_id,
        )

        uploaded = await client.storage.upload(
            b"hello,world", file_name="report.csv", category="data"
        )
        assert uploaded.id == file_id
        assert uploaded.file_name == "report.csv"

        listed = await client.storage.list_files(category="data")
        assert listed.meta.total == 1
        assert len(listed.items) == 1
        assert listed.items[0].id == file_id

        meta = await client.storage.get_metadata(file_id)
        assert meta.file_key.endswith("report.csv")

        presigned = await client.storage.get_presigned_url(file_id)
        assert presigned.download_url.startswith("https://s3.inductiv.dev/")
        assert presigned.expires_in == 900

        downloaded = await client.storage.download(file_id)
        assert downloaded == b"hello,world"

        chunks = [
            chunk
            async for chunk in client.storage.stream(file_id, range_header="bytes=0-4")
        ]
        assert b"".join(chunks) == b"hello"

        deleted = await client.storage.delete(file_id)
        assert deleted is True


@pytest.mark.asyncio
async def test_storage_subfolders() -> None:
    tenant_id = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    file_id = "11111111-2222-3333-4444-555555555555"
    list_folder_params: list[str | None] = []
    upload_bodies: list[bytes] = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if request.method == "POST" and path == "/api/v1/platform/storage/upload":
            body = request.read()
            upload_bodies.append(body)
            subfolder = "bronze/transformed" if b"bronze/transformed" in body else None
            file_key = (
                f"{tenant_id}/data/{subfolder}/{file_id}/events.json"
                if subfolder
                else f"{tenant_id}/data/{file_id}/events.json"
            )
            return httpx.Response(
                201,
                json={
                    "payload": {
                        "id": file_id,
                        "tenant_id": tenant_id,
                        "category": "data",
                        "subfolder": subfolder,
                        "file_name": "events.json",
                        "file_key": file_key,
                    }
                },
            )

        if request.method == "GET" and path == "/api/v1/platform/storage/files":
            folder_name = request.url.params.get("folder_name")
            list_folder_params.append(folder_name)
            if folder_name == "bronze":
                return httpx.Response(
                    200,
                    json={
                        "payload": [
                            {
                                "type": "folder",
                                "folder_name": "transformed",
                                "subfolder": "bronze/transformed",
                            },
                            {
                                "type": "file",
                                "id": file_id,
                                "tenant_id": tenant_id,
                                "category": "data",
                                "subfolder": "bronze",
                                "file_name": "raw.json",
                                "file_key": f"{tenant_id}/data/bronze/{file_id}/raw.json",
                            },
                        ],
                        "meta": {"total": 2, "has_next": False, "page": 1, "limit": 20},
                    },
                )
            return httpx.Response(
                200,
                json={
                    "payload": [
                        {
                            "type": "folder",
                            "folder_name": "bronze",
                            "subfolder": "bronze",
                        },
                        {
                            "type": "file",
                            "id": file_id,
                            "tenant_id": tenant_id,
                            "category": "data",
                            "file_name": "root.csv",
                            "file_key": f"{tenant_id}/data/{file_id}/root.csv",
                        },
                    ],
                    "meta": {"total": 2, "has_next": False, "page": 1, "limit": 20},
                },
            )

        return httpx.Response(404, text=f"Unhandled {request.method} {path}")

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as http_client:
        client = ClarOSClient(
            base_url="https://api.claros.ai",
            httpx_client=http_client,
            tenant_id=tenant_id,
        )

        # Upload into nested subfolder
        asset = await client.storage.upload(
            b'{"ok": true}',
            file_name="events.json",
            category="data",
            subfolder="bronze/transformed",
        )
        assert asset.subfolder == "bronze/transformed"
        assert b'name="subfolder"' in upload_bodies[-1]
        assert b"bronze/transformed" in upload_bodies[-1]

        # Upload without subfolder omits the form field
        plain = await client.storage.upload(
            b'{"ok": true}', file_name="events.json", category="data"
        )
        assert plain.subfolder is None
        assert b'name="subfolder"' not in upload_bodies[-1]

        # List root (omits folder_name param)
        root_listing = await client.storage.list_files(category="data")
        assert list_folder_params[-1] is None
        assert isinstance(root_listing.items[0], StorageFolder)
        assert root_listing.items[0].folder_name == "bronze"
        assert root_listing.items[0].subfolder == "bronze"
        assert isinstance(root_listing.items[1], StorageAsset)
        assert root_listing.items[1].type == "file"
        assert root_listing.items[1].file_name == "root.csv"

        # Explicit empty folder_name sends ?folder_name=
        await client.storage.list_files(folder_name="")
        assert list_folder_params[-1] == ""

        # Drill into child folder using previous entry's subfolder
        sub_listing = await client.storage.list_files(
            category="data", folder_name=root_listing.items[0].subfolder
        )
        assert list_folder_params[-1] == "bronze"
        assert isinstance(sub_listing.items[0], StorageFolder)
        assert sub_listing.items[0].folder_name == "transformed"
        assert sub_listing.items[0].subfolder == "bronze/transformed"
        assert isinstance(sub_listing.items[1], StorageAsset)
        assert sub_listing.items[1].subfolder == "bronze"


@pytest.mark.asyncio
async def test_storage_update_sync_status() -> None:
    tenant_id = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    file_id = "11111111-2222-3333-4444-555555555555"
    captured: list[dict[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "PUT" and request.url.path == f"/api/v1/platform/storage/files/{file_id}":
            assert request.headers.get("X-Tenant-ID") == tenant_id
            body = json.loads(request.read().decode("utf-8"))
            captured.append(body)
            return httpx.Response(
                200,
                json={
                    "payload": {
                        "id": file_id,
                        "tenant_id": tenant_id,
                        "category": "data",
                        "file_name": "report.csv",
                        "sync_status": body["sync_status"],
                    }
                },
            )
        return httpx.Response(404, text=f"Unhandled {request.method} {request.url.path}")

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as http_client:
        client = ClarOSClient(
            base_url="https://api.claros.ai",
            httpx_client=http_client,
            tenant_id=tenant_id,
        )

        payload = StorageSyncStatus(
            asset_id=file_id,
            status="synced",
            stage="matching",
            message="Up to date",
            last_synced_at="2026-12-24T18:14:08Z",
            manual_sync_available_at="2026-12-24T18:19:07Z",
            updated_at="2026-12-24T18:14:08Z",
        )
        updated = await client.storage.update_sync_status(file_id, payload)
        assert isinstance(updated, StorageAsset)
        assert isinstance(updated.sync_status, StorageSyncStatus)
        assert updated.sync_status.status == "synced"
        assert updated.sync_status.stage == "matching"
        assert captured[0]["sync_status"]["asset_id"] == file_id
        assert captured[0]["sync_status"]["status"] == "synced"

        # Accepts dict and validates
        updated_dict = await client.storage.update_sync_status(
            file_id,
            {
                "asset_id": file_id,
                "status": "enqueued",
                "updated_at": "2026-12-24T18:20:00Z",
            },
        )
        assert isinstance(updated_dict.sync_status, StorageSyncStatus)
        assert updated_dict.sync_status.status == "enqueued"

        # Rejects invalid status before sending HTTP request
        with pytest.raises(Exception):
            await client.storage.update_sync_status(
                file_id,
                {
                    "asset_id": file_id,
                    "status": "paused",
                    "updated_at": "2026-12-24T18:20:00Z",
                },
            )
        assert len(captured) == 2
