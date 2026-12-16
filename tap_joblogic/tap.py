"""Joblogic tap class."""

from __future__ import annotations

from typing import Any

from hotglue_singer_sdk import Stream, Tap
from hotglue_singer_sdk import typing as th
from hotglue_singer_sdk.authenticators import OAuthAuthenticator
from typing_extensions import override

from tap_joblogic.auth import JoblogicAuthenticator
from tap_joblogic.streams import (
    CreditsStream,
    CustomersStream,
    InvoicesStream,
    NominalCodesStream,
    PurchaseOrdersStream,
    SupplierInvoicesStream,
    SuppliersStream,
    TaxCodesStream,
)

STREAM_TYPES = [
    CustomersStream,
    SuppliersStream,
    TaxCodesStream,
    NominalCodesStream,
    InvoicesStream,
    CreditsStream,
    PurchaseOrdersStream,
    SupplierInvoicesStream,
]

DEFAULT_TOKEN_URL = "https://staging-identityservice.joblogic.com/connect/token"


class TapJoblogic(Tap):
    """Singer tap for Joblogic."""

    name = "tap-joblogic"

    config_jsonschema = th.PropertiesList(
        th.Property("client_id", th.StringType, required=True),
        th.Property("client_secret", th.StringType, required=True),
        th.Property("tenant_id", th.StringType, required=True, description="Joblogic tenant GUID"),
        th.Property(
            "api_url",
            th.StringType,
            default="https://staging-api.joblogic.com",
            description="Joblogic API base URL",
        ),
        th.Property(
            "token_url",
            th.StringType,
            default=DEFAULT_TOKEN_URL,
            description="Joblogic identity server token endpoint",
        ),
        th.Property(
            "start_date",
            th.DateTimeType,
            default="2000-01-01T00:00:00Z",
            description="Earliest purchase order date raised to sync",
        ),
    ).to_dict()

    @override
    def discover_streams(self) -> list[Stream]:
        return [stream_class(tap=self) for stream_class in STREAM_TYPES]

    @classmethod
    def access_token_support(
        cls,
        connector: Any = None,
    ) -> tuple[type[OAuthAuthenticator], str]:
        token_url = DEFAULT_TOKEN_URL
        if connector is not None and getattr(connector, "config", None):
            token_url = connector.config.get("token_url") or DEFAULT_TOKEN_URL
        return JoblogicAuthenticator, token_url


if __name__ == "__main__":
    TapJoblogic.cli()
