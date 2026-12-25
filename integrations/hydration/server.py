"""Single-owner ChatGPT water logger. Serve only through a private MCP tunnel."""
import asyncio
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import urlsplit
from uuid import UUID
from zoneinfo import ZoneInfo

import httpx
import jwt
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from pydantic import Field

SCOPE = "hydration:write"


def https_setting(name):
    value = os.environ[name]
    url = urlsplit(value)
    if url.scheme != "https" or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError(f"{name} must be a fixed HTTPS URL")
    return value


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
    token_path = Path(os.environ["WATER_TOKEN_FILE"])
    if token_path.stat().st_mode & 0o077:
        raise ValueError("Make the water token file private (chmod 600)")
    diary_token = token_path.read_text().strip()
    if not diary_token.startswith("on_") or any(ch.isspace() for ch in diary_token):
        raise ValueError("Enter an OpenNutrition token in the private file")

    server = FastMCP("Cronicle water", host="127.0.0.1", port=8785, stateless_http=True, json_response=True,
                     transport_security=TransportSecuritySettings(allowed_hosts=hosts),
                     token_verifier=OwnerVerifier(issuer, resource),
                     auth=AuthSettings(issuer_url=issuer, resource_server_url=resource,
                                       required_scopes=[SCOPE], validate_token_resource=True))

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False,
                                             idempotentHint=True, openWorldHint=False))
    async def log_water(amount_ml: Annotated[int, Field(strict=True, ge=1, le=5000)],
                        diary_date: date, request_id: UUID) -> dict[str, Any]:
        """Record an explicitly requested drink of plain water. Ask if amount, units or local date are unclear.
        Use one new UUID per distinct drink and reuse it with the same date and mL for all retries.
        Success confirms only the diary write. HealthKit sync occurs on the iPhone."""
        today = datetime.now(zone).date()
        if not today - timedelta(days=6) <= diary_date <= today:
            raise ValueError("Choose a local date within the past six days or today")
        payload = {"amount_ml": amount_ml, "date": diary_date.isoformat(), "request_id": str(request_id)}
        try:
            async with httpx.AsyncClient(timeout=15, trust_env=False) as client:
                response = await client.post(diary + "/api/v1/integration/hydration", json=payload,
                                             headers={"Authorization": "Bearer " + diary_token})
            response.raise_for_status()
            receipt = response.json()
            if (not isinstance(receipt, dict) or any(receipt.get(k) != v for k, v in payload.items())
                    or not UUID(receipt["entry_id"])):
                raise ValueError
        except httpx.HTTPStatusError as exc:
            raise ValueError(f"Diary returned HTTP {exc.response.status_code}. Retain the request ID.") from None
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
            raise ValueError("Diary receipt unconfirmed. Retry with the same request ID and values.") from None
        return {"diary": "recorded", **payload, "entry_id": receipt["entry_id"], "healthkit": "unverified"}

    return server


if __name__ == "__main__":
    build_server().run(transport="streamable-http")
