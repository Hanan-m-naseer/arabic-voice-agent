"""Standalone connectivity smoke test for Hakim STT and TTS API.

Verifies your HAKIM_API_KEY and network connectivity to the Hakim realtime
WebSocket endpoint before starting the full LiveKit Agent.

Usage:
    python smoke_test.py "السلام عليكم"
    # or
    uv run smoke_test.py "السلام عليكم"
"""

from __future__ import annotations

import asyncio
import json
import os
import sys

import websockets
from dotenv import load_dotenv

load_dotenv(".env.local")
load_dotenv()


async def main() -> None:
    api_key = os.getenv("HAKIM_API_KEY")
    if not api_key:
        print("Error: HAKIM_API_KEY is not set in environment or .env file.")
        print("Please add HAKIM_API_KEY=hk_live_... to your .env or .env.local file.")
        sys.exit(1)

    voice = os.getenv("HAKIM_VOICE", "cmokbc2b1001pvu39wmj61b7h")
    text = sys.argv[1] if len(sys.argv) > 1 else "السلام عليكم ورحمة الله وبركاته"
    region = os.getenv("HAKIM_REGION", "auto")
    model = os.getenv("HAKIM_TTS_MODEL", "hakim-fast-v1")

    host = {
        "auto": "api.tryhakim.ai",
        "de": "de.api.tryhakim.ai",
        "uae": "uae.api.tryhakim.ai",
        "ksa": "ksa.api.tryhakim.ai",
    }.get(region, "api.tryhakim.ai")

    url = f"wss://{host}/v1/audio/speech/stream"

    print(f"Connecting to Hakim TTS endpoint: {url} (region: {region})...")
    print(f'Synthesizing test text: "{text}" with voice: {voice}')

    total_bytes = 0
    try:
        async with websockets.connect(
            url, additional_headers={"Authorization": f"Bearer {api_key}"}
        ) as ws:
            await ws.send(
                json.dumps(
                    {
                        "type": "session.update",
                        "session": {"model": model, "voice": voice},
                    }
                )
            )
            await ws.send(
                json.dumps(
                    {
                        "type": "speech.create",
                        "input": text,
                        "request_id": "smoke_test",
                    }
                )
            )

            async for raw in ws:
                if isinstance(raw, (bytes, bytearray)):
                    total_bytes += len(raw)
                    continue
                event = json.loads(raw)
                print(f"<- Received event: {event.get('type')}")
                if event.get("type") == "speech.done":
                    break
                if event.get("type") == "error":
                    print(f"Error from Hakim API: {event}")
                    sys.exit(1)

            await ws.send(json.dumps({"type": "session.close"}))

        duration_sec = total_bytes / 2 / 24000
        print(
            f"\nSUCCESS! Received {total_bytes} bytes of PCM-S16LE @ 24kHz audio (~{duration_sec:.2f}s)."
        )
        print("Hakim credentials and network connection are working correctly.")

    except websockets.exceptions.InvalidStatus as e:
        print(f"\nAuthentication or HTTP status error: {e}")
        print(
            "Please verify that your HAKIM_API_KEY is valid and has 'tts:write' permission."
        )
        sys.exit(1)
    except Exception as e:
        print(f"\nConnection failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
