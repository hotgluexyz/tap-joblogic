"""HTTP client and JoblogicStream base class."""

from __future__ import annotations

from functools import cached_property
from typing import Any

import requests
from hotglue_singer_sdk.authenticators import APIAuthenticatorBase
from hotglue_singer_sdk.streams import RESTStream
from typing_extensions import override

PAGE_SIZE = 50  # Joblogic's maximum page size


class JoblogicStream(RESTStream):
    """Joblogic stream: POST <path>/GetAll searches, paged by PageIndex."""

    rest_method = "POST"
    records_jsonpath = "$.Items[*]"
    # Extra fields merged into the search body (filters such as IncludeInactive).
    search_body: dict = {}

    @override
    @property
    def url_base(self) -> str:
        return self.config.get("api_url", "https://staging-api.joblogic.com").rstrip("/")

    @override
    @cached_property
    def authenticator(self) -> APIAuthenticatorBase:
        # One authenticator per tap, shared by its streams, so a token (and a
        # rotated refresh token) is reused within a run but never across configs.
        if getattr(self._tap, "_authenticator", None) is None:
            authenticator_cls, auth_endpoint = self._tap.access_token_support(self._tap)
            self._tap._authenticator = authenticator_cls(self, auth_endpoint=auth_endpoint)
        return self._tap._authenticator

    @override
    @property
    def http_headers(self) -> dict:
        return {"Content-Type": "application/json", "Accept": "application/json"}

    @override
    def prepare_request_payload(
        self,
        context: dict | None,
        next_page_token: Any | None,
    ) -> dict | None:
        return {
            "TenantId": self.config["tenant_id"],
            "PageIndex": next_page_token or 1,
            "PageSize": PAGE_SIZE,
            **self.search_body,
        }

    @override
    def get_next_page_token(
        self,
        response: requests.Response,
        previous_token: Any | None,
    ) -> Any | None:
        body = response.json()
        page = body.get("PageIndex") or previous_token or 1
        size = body.get("PageSize") or PAGE_SIZE
        if page * size < (body.get("TotalCount") or 0) and body.get("Items"):
            return page + 1
        return None

    @override
    def backoff_wait_generator(self):
        """Honor Retry-After on 429s; otherwise back off exponentially."""

        def wait(exc: Exception) -> float:
            response = getattr(exc, "response", None)
            retry_after = response.headers.get("Retry-After") if response is not None else None
            if retry_after and retry_after.isdigit():
                return int(retry_after) + 1
            return 30

        return self.backoff_runtime(value=wait)

    def request_json(self, method: str, path: str, params: dict | None = None) -> Any:
        """Call another Joblogic endpoint (e.g. a detail GET) with auth and retries."""

        def call() -> requests.Response:
            response = self.requests_session.request(
                method,
                self.url_base + path,
                params={"tenantId": self.config["tenant_id"], **(params or {})},
                headers={**self.http_headers, **self.authenticator.auth_headers},
                timeout=self.timeout,
            )
            self.validate_response(response)
            return response

        return self.request_decorator(call)().json()
