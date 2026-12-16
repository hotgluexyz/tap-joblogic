"""Joblogic Authentication."""

from __future__ import annotations

from hotglue_singer_sdk.authenticators import OAuthAuthenticator, SingletonMeta
from typing_extensions import override


# The SingletonMeta metaclass makes your streams reuse the same authenticator instance.
class JoblogicAuthenticator(OAuthAuthenticator, metaclass=SingletonMeta):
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
