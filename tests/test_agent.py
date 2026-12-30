"""Comprehensive test suite for the Arabic Voice Agent."""

from __future__ import annotations

import os

import pytest
from hakim_livekit import HakimSTT, HakimTTS
from livekit.agents import AgentSession, TurnHandlingOptions, inference, llm
from livekit.agents.types import DEFAULT_API_CONNECT_OPTIONS
from livekit.plugins import silero

from src.agent import Assistant, get_llm
from src.prompts import ARABIC_ASSISTANT_INSTRUCTIONS

# -----------------------------------------------------------------------------
# Test Fixtures & Scripted LLM for Deterministic Turn Testing
# -----------------------------------------------------------------------------


class ScriptedArabicLLMStream(llm.LLMStream):
    def __init__(self, *args, reply_text: str = "", **kwargs):
        super().__init__(*args, **kwargs)
        self._reply_text = reply_text

    async def _run(self) -> None:
        chunk = llm.ChatChunk(
            id="test-chunk-1",
            delta=llm.ChoiceDelta(
                content=self._reply_text,
                role="assistant",
            ),
        )
        self._event_ch.send_nowait(chunk)


class ScriptedArabicLLM(llm.LLM):
    def __init__(self, responses: dict[str, str] | None = None):
        super().__init__()
        self.responses = responses or {
            "default": "أهلاً بك! كيف يمكنني مساعدتك؟",
        }

    def chat(
        self,
        *,
        chat_ctx: llm.ChatContext,
        tools: list[llm.Tool] | None = None,
        conn_options: llm.APIConnectOptions = DEFAULT_API_CONNECT_OPTIONS,
        **kwargs,
    ) -> llm.LLMStream:
        last_msg = ""
        messages = (
            chat_ctx.messages() if callable(chat_ctx.messages) else chat_ctx.messages
        )
        for msg in reversed(messages):
            if msg.role == "user":
                last_msg = msg.text_content
                break

        reply = self.responses.get(last_msg, self.responses["default"])
        return ScriptedArabicLLMStream(
            self,
            chat_ctx=chat_ctx,
            tools=tools or [],
            conn_options=conn_options,
            reply_text=reply,
        )


# -----------------------------------------------------------------------------
# Unit & Integration Tests
# -----------------------------------------------------------------------------


def test_imports():
    """Verify all core dependencies and plugins import cleanly."""
    import hakim_livekit
    import livekit.agents
    import livekit.plugins.ai_coustics
    import livekit.plugins.openai
    import livekit.plugins.silero

    assert hakim_livekit is not None
    assert livekit.agents is not None
    assert livekit.plugins.silero is not None


def test_arabic_prompts():
    """Verify system instructions satisfy all Arabic voice agent criteria."""
    prompt = ARABIC_ASSISTANT_INSTRUCTIONS

    # Must specify Arabic language
    assert "العربية" in prompt
    # Must enforce concise spoken responses
    assert "قصيرة" in prompt or "موجزة" in prompt
    # Must prohibit markdown formatting and emojis for voice clarity
    assert "Markdown" in prompt or "ماركداون" in prompt
    assert "Emojis" in prompt or "الرموز التعبيرية" in prompt
    # Must include polite conversational examples
    assert "السلام عليكم" in prompt
    assert "الذكاء الاصطناعي" in prompt
    assert "شكراً" in prompt


def test_hakim_stt_configuration():
    """Verify Hakim STT initializes with Arabic default and correct capabilities."""
    os.environ["HAKIM_API_KEY"] = "test_key"
    stt = HakimSTT(language="ar")

    assert stt.provider == "Hakim"
    assert stt.model == "hakim-arab-v2"
    assert stt._opts.language == "ar"
    assert stt._opts.input_sample_rate == 16000
    assert stt.capabilities.streaming is True
    assert stt.capabilities.interim_results is True


def test_hakim_tts_configuration():
    """Verify Hakim TTS initializes with specified voice and fast model."""
    os.environ["HAKIM_API_KEY"] = "test_key"
    tts = HakimTTS(voice="cmokbc2b1001pvu39wmj61b7h", model="hakim-fast-v1")

    assert tts.provider == "Hakim"
    assert tts.model == "hakim-fast-v1"
    assert tts.sample_rate == 24000
    assert tts.capabilities.streaming is True


def test_silero_vad_initialization():
    """Verify Silero VAD loads into memory without issue."""
    vad = silero.VAD.load()
    assert vad is not None


def test_llm_selector_livekit_inference(monkeypatch):
    """Verify LLM selector defaults to LiveKit Inference when no OpenAI key is set."""
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "auto")
    monkeypatch.setenv("LIVEKIT_API_KEY", "test_lk_key")
    monkeypatch.setenv("LIVEKIT_API_SECRET", "test_lk_secret_32_characters_long_12345")

    llm_instance = get_llm()
    assert isinstance(llm_instance, inference.LLM)
    assert llm_instance.model == "openai/gpt-4.1-mini"


def test_llm_selector_openai(monkeypatch):
    """Verify LLM selector switches to OpenAI when key or provider is set."""
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-4o-mini")

    from livekit.plugins import openai

    llm_instance = get_llm()
    assert isinstance(llm_instance, openai.LLM)
    assert llm_instance.model == "gpt-4o-mini"


@pytest.mark.asyncio
async def test_agent_session_wiring():
    """Verify complete AgentSession wiring with Silero VAD, Hakim STT, Hakim TTS, and turn handling."""
    os.environ["HAKIM_API_KEY"] = "test_key"

    vad = silero.VAD.load()
    stt = HakimSTT(language="ar")
    tts = HakimTTS(voice="cmokbc2b1001pvu39wmj61b7h")

    session = AgentSession(
        vad=vad,
        stt=stt,
        tts=tts,
        turn_handling=TurnHandlingOptions(
            turn_detection=inference.TurnDetector(),
            interruption={"mode": "adaptive"},
            preemptive_generation={"enabled": True},
        ),
    )

    assert session is not None


@pytest.mark.asyncio
async def test_in_process_arabic_greeting_turn():
    """Verify a full in-process agent conversation turn with an Arabic greeting."""
    scripted_llm = ScriptedArabicLLM(
        responses={
            "السلام عليكم": "وعليكم السلام ورحمة الله! كيف يمكنني مساعدتك؟",
            "default": "أهلاً بك!",
        }
    )
    assistant = Assistant(llm_instance=scripted_llm)

    async with AgentSession() as session:
        await session.start(assistant)
        result = await session.run(user_input="السلام عليكم")
        result.expect.next_event().is_message(role="assistant")
        result.expect.no_more_events()


@pytest.mark.asyncio
async def test_in_process_arabic_qa_turn():
    """Verify a full in-process agent conversation turn with Arabic Q&A."""
    scripted_llm = ScriptedArabicLLM(
        responses={
            "ما هو الذكاء الاصطناعي؟": (
                "الذكاء الاصطناعي هو قدرة الحاسوب على محاكاة التفكير والتعلم البشري لحل المشكلات."
            ),
            "default": "شكراً لسؤالك!",
        }
    )
    assistant = Assistant(llm_instance=scripted_llm)

    async with AgentSession() as session:
        await session.start(assistant)
        result = await session.run(user_input="ما هو الذكاء الاصطناعي؟")
        result.expect.next_event().is_message(role="assistant")
        result.expect.no_more_events()
