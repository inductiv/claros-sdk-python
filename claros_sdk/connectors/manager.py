from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any, Literal, overload

import httpx

from claros_sdk.connectors.clickhouse import build_clickhouse_client
from claros_sdk.connectors.google import DEFAULT_SERVICE_VERSIONS, build_google_client
from claros_sdk.connectors.http import HTTPConnector, build_http_connector
from claros_sdk.connectors.models import (
    CachedConnectorToken,
    ConnectorResolveResponse,
    ConnectorSyncStatus,
    ConnectorTokenData,
)
from claros_sdk.connectors.stripe import build_stripe_client
from claros_sdk.connectors.xero import build_xero_client
from claros_sdk.exceptions import ClarOSAPIError, ClarOSError

if TYPE_CHECKING:
    import stripe
    from clickhouse_connect.driver.client import Client as ClickHouseClient
    from googleapiclient.discovery import Resource
    from xero_python.api_client import ApiClient as XeroApiClient

    import googleapiclient._apis.calendar.v3
    import googleapiclient._apis.drive.v3
    import googleapiclient._apis.gmail.v1
    import googleapiclient._apis.sheets.v4

    from claros_sdk.client import ClarOSClient

logger = logging.getLogger(__name__)


class ConnectorsManager:
    """
    Manager for ClarOS third-party connectors (Google, Stripe, ClickHouse, etc.).

    Handles credential resolution, in-memory caching with expiration/leeway,
    and official SDK client construction with applied credentials.
    """

    def __init__(
        self,
        client: ClarOSClient,
        leeway_seconds: float = 60.0,
    ) -> None:
        self._client = client
        self.leeway_seconds = leeway_seconds
        self._cache: dict[tuple[str | None, str], CachedConnectorToken] = {}
        self._locks: dict[tuple[str | None, str], asyncio.Lock] = {}

    def _get_lock(self, cache_key: tuple[str | None, str]) -> asyncio.Lock:
        if cache_key not in self._locks:
            self._locks[cache_key] = asyncio.Lock()
        return self._locks[cache_key]

    def clear_cache(
        self,
        key: str | None = None,
        tenant_id: str | None = None,
    ) -> None:
        """Clear cached tokens for a specific key (and optional tenant), or all keys if None."""
        if key is None and tenant_id is None:
            self._cache.clear()
        elif tenant_id is not None and key is not None:
            self._cache.pop((tenant_id, key), None)
        elif tenant_id is not None:
            for k in [k for k in self._cache if k[0] == tenant_id]:
                self._cache.pop(k, None)
        else:
            for k in [k for k in self._cache if k[1] == key]:
                self._cache.pop(k, None)

    async def resolve(
        self,
        key: str,
        force_refresh: bool = False,
        tenant_id: str | None = None,
    ) -> ConnectorTokenData:
        """
        Resolve connection credentials for the specified key from ClarOS API.
        Caches token in-memory per (tenant, key) and reuses it if still valid according to expires_at / expires_in.
        """
        headers = self._client.get_tenant_headers(tenant_id=tenant_id)
        cache_key = (headers.get("X-Tenant-ID"), key)

        if not force_refresh and cache_key in self._cache:
            cached = self._cache[cache_key]
            if cached.is_valid(leeway_seconds=self.leeway_seconds):
                return cached.data

        lock = self._get_lock(cache_key)
        async with lock:
            if not force_refresh and cache_key in self._cache:
                cached = self._cache[cache_key]
                if cached.is_valid(leeway_seconds=self.leeway_seconds):
                    return cached.data

            path = f"/api/v1/platform/connectors/{key}/resolve"
            params = {"tenant_id": tenant_id} if tenant_id else None
            try:
                res = await self._client.get(path, params=params, headers=headers or None)
            except ClarOSAPIError:
                raise
            except Exception as exc:
                raise ClarOSError(
                    f"Failed to resolve connector credentials for key '{key}': {exc}"
                ) from exc

            if isinstance(res, dict) and "payload" in res and isinstance(res["payload"], dict):
                token_data = ConnectorTokenData.model_validate(res["payload"])
            elif isinstance(res, dict) and "data" in res and isinstance(res["data"], dict):
                token_data = ConnectorTokenData.model_validate(res["data"])
            elif isinstance(res, dict) and ("token" in res or "credentials" in res):
                token_data = ConnectorTokenData.model_validate(res)
            else:
                try:
                    resp_model = ConnectorResolveResponse.model_validate(res)
                    if resp_model.payload is not None:
                        token_data = resp_model.payload
                    elif resp_model.data is not None:
                        token_data = resp_model.data
                    else:
                        raise ValueError("No payload or data in response")
                except Exception as exc:
                    raise ClarOSError(
                        f"Unexpected connector response structure from '{path}': {res}"
                    ) from exc

            self._cache[cache_key] = CachedConnectorToken(token_data)
            return token_data

    get_token = resolve

    async def update_sync_status(
        self,
        key: str,
        sync_status: ConnectorSyncStatus | dict[str, Any],
        tenant_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Update sync_status on a ClarOS connector via PUT /api/v1/platform/connectors/{key}.

        Accepts a connection key (e.g. 'demo-stripe') or connector UUID, matching resolve().
        Validates the payload against the fixed ConnectorSyncStatus schema before sending.
        """
        validated = (
            sync_status
            if isinstance(sync_status, ConnectorSyncStatus)
            else ConnectorSyncStatus.model_validate(sync_status)
        )
        headers = self._client.get_tenant_headers(tenant_id=tenant_id)
        params = {"tenant_id": tenant_id} if tenant_id else None
        path = f"/api/v1/platform/connectors/{key}"
        try:
            return await self._client.put(
                path,
                json={"sync_status": validated.model_dump(mode="json")},
                params=params,
                headers=headers or None,
            )
        except ClarOSAPIError:
            raise
        except Exception as exc:
            raise ClarOSError(
                f"Failed to update connector sync status for '{key}': {exc}"
            ) from exc

    @overload
    async def google(
        self,
        key: str,
        service: Literal["sheets"] = "sheets",
        version: Literal["v4"] | None = None,
        force_refresh: bool = False,
        tenant_id: str | None = None,
        **kwargs: Any,
    ) -> googleapiclient._apis.sheets.v4.SheetsResource: ...

    @overload
    async def google(
        self,
        key: str,
        service: Literal["drive"],
        version: Literal["v3"] | None = None,
        force_refresh: bool = False,
        tenant_id: str | None = None,
        **kwargs: Any,
    ) -> googleapiclient._apis.drive.v3.DriveResource: ...

    @overload
    async def google(
        self,
        key: str,
        service: Literal["gmail"],
        version: Literal["v1"] | None = None,
        force_refresh: bool = False,
        tenant_id: str | None = None,
        **kwargs: Any,
    ) -> googleapiclient._apis.gmail.v1.GmailResource: ...

    @overload
    async def google(
        self,
        key: str,
        service: Literal["calendar"],
        version: Literal["v3"] | None = None,
        force_refresh: bool = False,
        tenant_id: str | None = None,
        **kwargs: Any,
    ) -> googleapiclient._apis.calendar.v3.CalendarResource: ...

    @overload
    async def google(
        self,
        key: str,
        service: str,
        version: str | None = None,
        force_refresh: bool = False,
        tenant_id: str | None = None,
        **kwargs: Any,
    ) -> Resource: ...

    async def google(
        self,
        key: str,
        service: str | None = None,
        version: str | None = None,
        force_refresh: bool = False,
        tenant_id: str | None = None,
        **kwargs: Any,
    ) -> Any:
        """
        Obtain official Google API client resource with credentials for connection key.

        Parameters:
            key: Connection key configured in ClarOS (e.g. 'sheets').
            service: Google service name ('sheets', 'drive', etc.). If None, infers from key or defaults to 'sheets'.
            version: API version (e.g. 'v4' for sheets). If None, uses default version for service.
            force_refresh: Whether to force re-fetching the token from ClarOS.
            tenant_id: Optional ClarOS tenant ID override for credential resolution.
            **kwargs: Extra arguments passed to googleapiclient.discovery.build().
        """
        token_data = await self.resolve(key, force_refresh=force_refresh, tenant_id=tenant_id)

        if service is None:
            service = key if key in DEFAULT_SERVICE_VERSIONS else "sheets"

        return build_google_client(
            token_data=token_data,
            service=service,
            version=version,
            **kwargs,
        )

    async def stripe(
        self,
        key: str,
        force_refresh: bool = False,
        tenant_id: str | None = None,
        **kwargs: Any,
    ) -> stripe.StripeClient:
        """
        Obtain official StripeClient with API key credentials for connection key.

        Parameters:
            key: Connection key configured in ClarOS (e.g. 'stripe').
            force_refresh: Whether to force re-fetching the token from ClarOS.
            tenant_id: Optional ClarOS tenant ID override for credential resolution.
            **kwargs: Extra arguments passed to stripe.StripeClient().
        """
        token_data = await self.resolve(key, force_refresh=force_refresh, tenant_id=tenant_id)

        return build_stripe_client(token_data=token_data, **kwargs)

    async def clickhouse(
        self,
        key: str,
        force_refresh: bool = False,
        tenant_id: str | None = None,
        **kwargs: Any,
    ) -> ClickHouseClient:
        """
        Obtain official ClickHouse client with credentials for connection key.

        Parameters:
            key: Connection key configured in ClarOS (e.g. 'clickhouse').
            force_refresh: Whether to force re-fetching the credentials from ClarOS.
            tenant_id: Optional ClarOS tenant ID override for credential resolution.
            **kwargs: Extra arguments passed to clickhouse_connect.get_client().
        """
        token_data = await self.resolve(key, force_refresh=force_refresh, tenant_id=tenant_id)

        return build_clickhouse_client(token_data=token_data, **kwargs)

    async def xero(
        self,
        key: str,
        force_refresh: bool = False,
        tenant_id: str | None = None,
        **kwargs: Any,
    ) -> XeroApiClient:
        """
        Obtain official Xero ApiClient with credentials for connection key.

        Parameters:
            key: Connection key configured in ClarOS (e.g. 'xero').
            force_refresh: Whether to force re-fetching the token from ClarOS.
            tenant_id: Optional ClarOS tenant ID override for credential resolution.
            **kwargs: Extra arguments passed to build_xero_client() (use ``xero_tenant_id`` to override the Xero org ID).
        """
        token_data = await self.resolve(key, force_refresh=force_refresh, tenant_id=tenant_id)

        return build_xero_client(token_data=token_data, **kwargs)

    async def http(
        self,
        key: str,
        force_refresh: bool = False,
        httpx_client: httpx.AsyncClient | None = None,
        tenant_id: str | None = None,
        **kwargs: Any,
    ) -> HTTPConnector:
        """
        Obtain HTTP connector with credentials and authentication applied.

        Parameters:
            key: Connection key configured in ClarOS (e.g. 'public-api', 'partner-api').
            force_refresh: Whether to force re-fetching credentials from ClarOS.
            httpx_client: Optional custom httpx.AsyncClient instance.
            tenant_id: Optional ClarOS tenant ID override for credential resolution.
        """
        token_data = await self.resolve(key, force_refresh=force_refresh, tenant_id=tenant_id)
        client = httpx_client or self._client._client
        return build_http_connector(token_data=token_data, httpx_client=client, **kwargs)

    mcp = http

    async def http_get(
        self,
        key: str,
        path: str = "",
        force_refresh: bool = False,
        tenant_id: str | None = None,
        **kwargs: Any,
    ) -> httpx.Response:
        """Execute a GET request on the HTTP connector for the specified connection key."""
        conn = await self.http(key, force_refresh=force_refresh, tenant_id=tenant_id)
        return await conn.get(path=path, **kwargs)

    async def http_post(
        self,
        key: str,
        body: Any = None,
        path: str = "",
        force_refresh: bool = False,
        tenant_id: str | None = None,
        **kwargs: Any,
    ) -> httpx.Response:
        """Execute a POST request on the HTTP connector for the specified connection key."""
        conn = await self.http(key, force_refresh=force_refresh, tenant_id=tenant_id)
        return await conn.post(path=path, body=body, **kwargs)

    mcp_get = http_get
    mcp_post = http_post


