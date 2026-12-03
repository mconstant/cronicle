#!/usr/bin/env python3
"""Run a single ambient proposal turn using the installed Hermes source."""
import os
import sys


def main():
    try:
        sys.path.insert(0, os.getcwd())
        from run_agent import AIAgent

        agent = AIAgent(
            provider="ollama-cloud",
            model=sys.argv[1],
            api_key=os.environ["OLLAMA_API_KEY"],
            enabled_toolsets=[],
            quiet_mode=True,
            save_trajectories=False,
            skip_context_files=True,
            skip_memory=True,
            skip_background_review=True,
            max_iterations=1,
            platform="cli",
        )
        result = agent.run_conversation(sys.stdin.buffer.read().decode("utf-8"))
        if (not isinstance(result, dict) or result.get("completed") is not True
                or any(result.get(flag, False) is not False for flag in ("failed", "partial", "interrupted"))):
            return 1
        final = result.get("final_response")
        if not isinstance(final, str) or not final.strip():
            return 1
        payload = final.encode("utf-8")
        fd = os.open(sys.argv[2], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as response:
            response.write(payload)
    except Exception:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
