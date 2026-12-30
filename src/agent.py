import logging
import os

from dotenv import load_dotenv
from hakim_livekit import HakimSTT, HakimTTS
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    JobContext,
    TurnHandlingOptions,
    cli,
    inference,
    room_io,
)
from livekit.plugins import ai_coustics, silero

try:
    from prompts import ARABIC_ASSISTANT_INSTRUCTIONS
except ImportError:
    from src.prompts import ARABIC_ASSISTANT_INSTRUCTIONS

# Load environment configuration (.env.local takes precedence over .env)
load_dotenv(".env.local")
load_dotenv()

logger = logging.getLogger("arabic-voice-agent")

def get_llm():
    """Select and instantiate a fast LLM provider for low-latency conversational Arabic.

    Supports either:
    1. Direct OpenAI plugin (via `OPENAI_API_KEY`)
    2. LiveKit Cloud Inference (default, uses `LIVEKIT_API_KEY` / `LIVEKIT_API_SECRET`)
    """
    provider = os.getenv("LLM_PROVIDER", "auto").lower()
    openai_key = os.getenv("OPENAI_API_KEY")

    if provider == "openai" or (provider == "auto" and openai_key):
        from livekit.plugins import openai

        model_name = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        logger.info("Using OpenAI LLM provider (model: %s)", model_name)
        return openai.LLM(model=model_name)
    else:
        # Default to LiveKit Cloud Inference — fast and requires no external provider infrastructure
        model_name = os.getenv("LIVEKIT_INFERENCE_MODEL", "openai/gpt-4.1-mini")
        logger.info("Using LiveKit Cloud Inference LLM (model: %s)", model_name)
        return inference.LLM(model=model_name)


class Assistant(Agent):
    """Conversational Arabic voice assistant."""

    def __init__(self, llm_instance=None) -> None:
        super().__init__(
            llm=llm_instance or get_llm(),
            instructions=ARABIC_ASSISTANT_INSTRUCTIONS,
        )


server = AgentServer()
agent_name = os.getenv("LIVEKIT_AGENT_NAME", "arabic-voice-agent")


@server.rtc_session(agent_name=agent_name)
async def arabic_voice_agent(ctx: JobContext):
    """Entry point for each WebRTC room session."""
    ctx.log_context_fields = {
        "room": ctx.room.name,
    }

    logger.info("Starting Arabic Voice Agent session in room: %s", ctx.room.name)

    # 1. Voice Activity Detection (Silero VAD)
    vad = silero.VAD.load()

    # 2. Hakim Arabic Speech-to-Text (STT)
    stt_language = os.getenv("HAKIM_STT_LANGUAGE", "ar")
    hakim_region = os.getenv("HAKIM_REGION", "auto")
    stt_provider = HakimSTT(
        language=stt_language,
        region=hakim_region,
    )

    # 3. Hakim Arabic Text-to-Speech (TTS)
    hakim_voice = os.getenv("HAKIM_VOICE", "cmokbc2b1001pvu39wmj61b7h")
    hakim_tts_model = os.getenv("HAKIM_TTS_MODEL", "hakim-fast-v1")
    tts_provider = HakimTTS(
        voice=hakim_voice,
        model=hakim_tts_model,
        region=hakim_region,
    )

    # 4. Turn handling & interruption (barge-in)
    session = AgentSession(
        vad=vad,
        stt=stt_provider,
        tts=tts_provider,
        turn_handling=TurnHandlingOptions(
            turn_detection=inference.TurnDetector(),
            interruption={"mode": "adaptive"},
            preemptive_generation={"enabled": True},
        ),
    )

    # 5. Start session with audio input options (including background noise cancellation)
    await session.start(
        agent=Assistant(),
        room=ctx.room,
        room_options=room_io.RoomOptions(
            audio_input=room_io.AudioInputOptions(
                noise_cancellation=ai_coustics.audio_enhancement(
                    model=ai_coustics.EnhancerModel.QUAIL_VF_S
                ),
            ),
        ),
    )

    # 6. Connect agent to the room and listen for participant audio
    await ctx.connect()
    logger.info("Agent connected to room and listening for Arabic speech.")


if __name__ == "__main__":
    cli.run_app(server)
