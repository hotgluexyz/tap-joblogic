"""Joblogic Authentication."""

from __future__ import annotations

from hotglue_singer_sdk.authenticators import OAuthAuthenticator
from typing_extensions import override


class JoblogicAuthenticator(OAuthAuthenticator):
    """Client-credentials authenticator for the Joblogic identity server."""

    @override
    @property
    def oauth_request_body(self) -> dict:
        """Return the client-credentials token request body."""
        return {
            "grant_type": "client_credentials",
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "scope": "JL.Api",
        }

    @override
    def update_access_token(self) -> None:
        """Request a token directly from Joblogic.

        Client credentials have no refresh token for Hotglue to manage, and
        Hotglue's token API only serves linked connectors, not this source.
        """
        self.update_access_token_locally()
