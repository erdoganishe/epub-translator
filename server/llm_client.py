"""Thin client for the local LM Studio OpenAI-compatible server."""

import os

import requests

# LM Studio runs natively on the host (needs Metal GPU access), not in a
# container - when this runs inside Docker, override via LM_STUDIO_URL to
# something like http://host.docker.internal:1234/v1/chat/completions
LM_STUDIO_URL = os.environ.get("LM_STUDIO_URL", "http://127.0.0.1:1234/v1/chat/completions")


def chat(messages: list[dict], model: str, temperature: float = 0) -> str:
    resp = requests.post(
        LM_STUDIO_URL,
        json={"model": model, "temperature": temperature, "messages": messages},
        timeout=600,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]
