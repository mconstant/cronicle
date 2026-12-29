"""Outbound single-owner Sites worker. Never start it against a live diary without approval."""

import argparse
import asyncio
import os
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID
from zoneinfo import ZoneInfo

import httpx

from diary import DiaryFailure, https_setting, nutrition_exchange, private_token, record_water, validate_date, water_token


def fixed_origin(name):
    url = urlsplit(https_setting(name))
    if url.path not in ("", "/") or url.port not in (None, 443):
        raise ValueError(f"{name} must be a fixed HTTPS origin on port 443")
    return "https://" + url.hostname


@dataclass(frozen=True)
class WorkerConfig:
    site: str
    diary: str
    owner: str = field(repr=False)
    service: str = field(repr=False)
    poller: str = field(repr=False)
    token: str = field(repr=False)

    @classmethod
    def load(cls):
        site, diary = fixed_origin("WATER_SITE_ORIGIN"), fixed_origin("WATER_DIARY_URL")
        if site == diary:
            raise ValueError("Site and private diary must be distinct origins")
        return cls(
            site,
            diary,
            os.environ["WATER_OWNER_ID"],
            private_token(Path(os.environ["WATER_SERVICE_FILE"])),
            private_token(Path(os.environ["WATER_POLLER_FILE"])),
            water_token(),
        )


def normalized_id(value):
    identifier = UUID(value)
    if str(identifier) != value or identifier.version not in range(1, 9):
        raise ValueError("Invalid UUID")
    return value


def water_payload(job, now):
    if set(job) != {"lease_until", "expires_at", "request_id", "lease_id", "amount_ml", "diary_date"}:
        raise ValueError("Unexpected job fields")
    if type(job["amount_ml"]) is not int or not 1 <= job["amount_ml"] <= 5000:
        raise ValueError("Invalid volume")
    validate_lease(job, now)
    day = date.fromisoformat(job["diary_date"])
    if day.isoformat() != job["diary_date"]:
        raise ValueError("Invalid date")
    validate_date(day, ZoneInfo(os.environ.get("WATER_TIMEZONE", "UTC")))
    return {"request_id": job["request_id"], "date": day.isoformat(), "amount_ml": job["amount_ml"]}


def validate_lease(job, now):
    if type(job["lease_until"]) is not int or type(job["expires_at"]) is not int:
        raise ValueError("Invalid deadlines")
    if (
        not now + 16000 < job["lease_until"] <= min(job["expires_at"], now + 65000)
        or job["expires_at"] > now + 3605000
    ):
        raise ValueError("Lease is unsafe for a diary write")


async def cycle(config, client, nutrition=False):
    route = "/worker/nutrition" if nutrition else "/worker"
    headers = {
        "OAI-Sites-Authorization": "Bearer " + config.service,
        "X-Cronicle-Poller": config.poller,
        "X-Cronicle-Owner": config.owner,
    }
    response = await client.post(
        config.site + route + "/claim", json={}, headers=headers, follow_redirects=False
    )
    response.raise_for_status()
    claim = response.json()
    if not isinstance(claim, dict) or set(claim) != {"job"}:
        raise ValueError("Invalid Site claim")
    job = claim["job"]
    if job is None:
        return False
    ack = {name: normalized_id(job[name]) for name in ("request_id", "lease_id")}
    if nutrition:
        ack.update(operation=job["operation"], phase=job["state"])
        try:
            validate_lease(job, int(time.time() * 1000))
            async with asyncio.timeout(15):
                ack.update(await nutrition_exchange(client, config, job))
        except DiaryFailure as exc:
            ack["outcome"] = exc.outcome
        except (ValueError, TypeError, KeyError, AttributeError):
            ack["outcome"] = "needs_review"
        except (httpx.HTTPError, TimeoutError):
            ack["outcome"] = "retry"
    else:
        try:
            payload = water_payload(job, int(time.time() * 1000))
        except (ValueError, TypeError, KeyError, AttributeError):
            ack["outcome"] = "needs_review"
        else:
            try:
                async with asyncio.timeout(15):
                    receipt = await record_water(client, config.diary, config.token, payload)
                ack.update(outcome="diary_recorded", entry_id=receipt["entry_id"])
            except DiaryFailure as exc:
                ack["outcome"] = exc.outcome
            except TimeoutError:
                ack["outcome"] = "retry"
    result = await client.post(
        config.site + route + "/ack", json=ack, headers=headers, follow_redirects=False
    )
    result.raise_for_status()
    return True


async def run(nutrition=False):
    config = WorkerConfig.load()
    backoff = 5
    async with httpx.AsyncClient(timeout=10, trust_env=False, follow_redirects=False) as client:
        while True:
            try:
                worked = await cycle(config, client, nutrition)
                backoff = 5
                await asyncio.sleep(1 if worked else 15)
            except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
                # Never emit bodies, tokens, request identifiers, or private origins.
                print("Site exchange unconfirmed; retrying after backoff.", flush=True)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--nutrition", action="store_true", help="Consume the separately credentialed nutrition queue")
    asyncio.run(run(parser.parse_args().nutrition))
