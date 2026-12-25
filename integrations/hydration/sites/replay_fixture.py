"""One isolated poll using loopback-only test transports and public fixture credentials."""

import asyncio
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from poller import WorkerConfig, cycle


async def main():
    site_port, diary_port, phase, *queue = sys.argv[1:]
    nutrition = queue == ["nutrition"]
    config = WorkerConfig(
        "https://site.invalid",
        "https://diary.invalid",
        "owner",
        "service-fixture",
        "nutrition-poll-fixture" if nutrition else "poll-fixture",
        "on_fixture",
    )
    async with httpx.AsyncClient(trust_env=False) as local:

        async def route(req):
            ports = {"site.invalid": int(site_port), "diary.invalid": int(diary_port)}
            if phase == "lose-ack" and req.url.host == "site.invalid" and req.url.path.endswith("/ack"):
                raise httpx.ReadTimeout("Simulated crash after diary write")
            return await local.post(
                f"http://127.0.0.1:{ports[req.url.host]}{req.url.path}",
                headers=req.headers,
                content=req.content,
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(route)) as client:
            try:
                worked = await cycle(config, client, nutrition)
            except httpx.ReadTimeout:
                if phase != "lose-ack":
                    raise
            else:
                if not worked or phase == "lose-ack":
                    raise RuntimeError("Expected a claimed job and the specified acknowledgment outcome")


if __name__ == "__main__":
    asyncio.run(main())
