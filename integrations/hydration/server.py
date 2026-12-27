"""Legacy water-only private tunnel. Nutrition grants are accepted by the Sites queue only."""
import asyncio
import os
from datetime import date
from typing import Annotated, Any
from urllib.parse import urlsplit
from uuid import UUID
from zoneinfo import ZoneInfo

import httpx
import jwt
from diary import https_setting, record_water, validate_date, water_token
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import Field

SCOPE = "hydration:write"


class OwnerVerifier:
    def __init__(self, issuer, resource):
        self.issuer = issuer
        self.resource = resource
        self.subject = os.environ["WATER_OWNER_SUB"]
        self.client = os.environ["WATER_CLIENT_ID"]
        self.keys = jwt.PyJWKClient(https_setting("WATER_JWKS_URL"), timeout=5)

    async def verify_token(self, token):
        try:
            key = await asyncio.to_thread(self.keys.get_signing_key_from_jwt, token)
            claims = jwt.decode(token, key.key, algorithms=["RS256"], audience=self.resource,
                                issuer=self.issuer, options={"require": ["sub", "exp", "scope"]})
        except jwt.PyJWTError:
            return None
        client = claims.get("client_id", claims.get("azp"))
        scopes = claims["scope"]
        if client != self.client or claims["sub"] != self.subject or not isinstance(scopes, str) or SCOPE not in scopes.split():
            return None
        return AccessToken(token=token, client_id=client, scopes=[SCOPE], expires_at=claims["exp"],
                           subject=self.subject, resource=self.resource)


def build_server():
    issuer = https_setting("WATER_ISSUER")
    resource = https_setting("WATER_RESOURCE")
    if urlsplit(resource).path != "/mcp":
        raise ValueError("WATER_RESOURCE must end at /mcp")
    hosts = ["127.0.0.1:8785", urlsplit(resource).netloc]
    diary = https_setting("WATER_DIARY_URL").rstrip("/")
    zone = ZoneInfo(os.environ["WATER_TIMEZONE"])
    diary_token = water_token()

    server = FastMCP("Cronicle water", host="127.0.0.1", port=8785, stateless_http=True, json_response=True,
                     transport_security=TransportSecuritySettings(allowed_hosts=hosts),
                     token_verifier=OwnerVerifier(issuer, resource),
                     auth=AuthSettings(issuer_url=issuer, resource_server_url=resource,
                                       required_scopes=[SCOPE], validate_token_resource=True))

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False,
                                             idempotentHint=True, openWorldHint=False))
    async def log_water(amount_ml: Annotated[int, Field(strict=True, ge=1, le=5000)],
                        diary_date: date, request_id: UUID) -> dict[str, Any]:
        """Record plain water the owner already consumed, with a clear amount and local date.
        In an authorized AUTO diary session, a clear intake report is enough to log it.
        Otherwise require the owner's approval. Ask if amount, units or local date are unclear.
        Use one new UUID per distinct drink and reuse it with the same date and mL for all retries.
        Success confirms only the diary write. HealthKit sync occurs on the iPhone."""
        validate_date(diary_date, zone)
        payload = {"amount_ml": amount_ml, "date": diary_date.isoformat(), "request_id": str(request_id)}
        async with httpx.AsyncClient(timeout=15, trust_env=False) as client:
            return await record_water(client, diary, diary_token, payload)

    return server


if __name__ == "__main__":
    build_server().run(transport="streamable-http")
