# Arabic Voice AI Agent (LiveKit + Hakim AI)

A real-time, low-latency Arabic conversational voice agent built on the official [LiveKit Agents for Python](https://github.com/livekit/agents) starter template and powered by [Hakim AI](https://tryhakim.ai)'s official LiveKit integration for Arabic Speech-to-Text (STT) and Text-to-Speech (TTS).

---

## 1. Architecture & Realtime Audio Pipeline

```
                                      ┌─────────────────────────────────────────────────────────┐
                                      │                      LiveKit Room                       │
                                      │               (WebRTC Audio Streaming)                  │
                                      └──────────────┬───────────────────────────▲──────────────┘
                                                     │                           │
                                         User Audio  │                           │ Synthesized Speech
                                         (PCM16)     │                           │ (PCM16 @ 24kHz)
                                                     ▼                           │
                                      ┌──────────────────────────────────────────┴──────────────┐
                                      │                   AgentSession (Worker)                 │
                                      │                                                         │
                                      │  ┌───────────────────────┐   ┌───────────────────────┐  │
                                      │  │      Silero VAD       │   │  Turn Detection /     │  │
                                      │  │ (Voice Activity Det.) │   │  Adaptive Interruption│  │
                                      │  └───────────────────────┘   └───────────────────────┘  │
                                      └──────────────┬───────────────────────────▲──────────────┘
                                                     │                           │
                                         Resampled   │                           │ Plain Arabic Text
                                         Frames      │                           │
                                                     ▼                           │
   ┌──────────────────────────────────┐        ┌───────────┐               ┌───────────┐        ┌──────────────────────────────────┐
   │            Hakim STT             │───────▶│ LiveKit   │──────────────▶│  Fast     │───────▶│            Hakim TTS             │
   │  wss://api.tryhakim.ai/v1/audio/ │        │ Speech    │ Final Arabic  │  Cloud    │        │  wss://api.tryhakim.ai/v1/audio/ │
   │      transcriptions/stream       │        │ Events    │ Text Stream   │  LLM      │        │          speech/stream           │
   │      (Model: hakim-arab-v2)      │        │           │               │           │        │      (Model: hakim-fast-v1)      │
   └──────────────────────────────────┘        └───────────┘               └───────────┘        └──────────────────────────────────┘
```

- **LiveKit Agents (`AgentSession`)**: Handles the WebRTC pipeline, audio resampling, participant connection, and session lifecycle.
- **Voice Activity Detection & Barge-In**: Silero VAD + LiveKit Turn Detector handle turn-taking, end-of-turn detection, and immediate interruption (barge-in) when the user speaks while the agent is talking.
- **Hakim STT (`HakimSTT`)**: Streams audio to Hakim's realtime Arabic ASR engine (`hakim-arab-v2`) via persistent WebSockets, emitting live transcriptions.
- **Fast Cloud LLM**: High-speed conversational LLM via LiveKit Cloud Inference (`openai/gpt-4.1-mini`, `google/gemini-2.5-flash`) or direct OpenAI (`gpt-4o-mini`).
- **Hakim TTS (`HakimTTS`)**: High-speed, natural Arabic voice synthesis using `hakim-fast-v1` (<120ms TTFB) streaming audio back to the user in 24kHz PCM.

---

## 2. Prerequisites

- Python 3.10 to 3.14
- A [LiveKit Cloud](https://cloud.livekit.io/) account (free tier available)
- A [Hakim AI](https://tryhakim.ai/) account with an API key (`stt:write` and `tts:write` scopes)
- [uv](https://docs.astral.sh/uv/) (recommended) or standard `pip`

---

## 3. Installation

Clone or navigate to the project directory:

```bash
cd arabic-voice-agent
```

### Option A: Using `uv` (Recommended by LiveKit Starter)

```bash
# Sync dependencies and create virtual environment automatically
uv sync
```

### Option B: Using standard Python `venv` & `pip`

```bash
# Create virtual environment
python -m venv .venv

# Activate virtual environment
# On Windows (PowerShell):
.venv\Scripts\Activate.ps1
# On Linux/macOS:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

---

## 4. Configuration

Copy the example environment file:

```bash
cp .env.example .env.local
```

Open `.env.local` and set your credentials:

```ini
# 1. LiveKit Cloud Credentials (https://cloud.livekit.io -> Project Settings -> Keys)
LIVEKIT_URL=wss://your-project.livekit.cloud
LIVEKIT_API_KEY=your_livekit_api_key
LIVEKIT_API_SECRET=your_livekit_api_secret

# 2. Hakim API Credentials (https://tryhakim.ai -> Settings -> API keys)
HAKIM_API_KEY=hk_live_your_hakim_api_key
HAKIM_VOICE=cmokbc2b1001pvu39wmj61b7h
HAKIM_REGION=auto
HAKIM_STT_LANGUAGE=ar
HAKIM_TTS_MODEL=hakim-fast-v1

# 3. LLM Configuration
# "auto" uses LiveKit Cloud Inference by default (no separate LLM key needed!)
LLM_PROVIDER=auto
LIVEKIT_INFERENCE_MODEL=openai/gpt-4.1-mini

# If you prefer using your own OpenAI API key directly:
# OPENAI_API_KEY=sk-...
# OPENAI_MODEL=gpt-4o-mini
```

---

## 5. Verify Hakim Connectivity (Smoke Test)

Before connecting to LiveKit, verify that your Hakim API credentials and network path can reach the realtime endpoint:

```bash
# Using uv:
uv run python smoke_test.py "السلام عليكم ورحمة الله وبركاته"

# Or using active venv:
python smoke_test.py "السلام عليكم ورحمة الله وبركاته"
```

You should see:
```text
Connecting to Hakim TTS endpoint: wss://api.tryhakim.ai/v1/audio/speech/stream...
Synthesizing test text: "السلام عليكم ورحمة الله وبركاته" with voice: cmokbc2b1001pvu39wmj61b7h
<- Received event: session.created
<- Received event: speech.started
<- Received event: speech.done

SUCCESS! Received 64512 bytes of PCM-S16LE @ 24kHz audio (~1.34s).
Hakim credentials and network connection are working correctly.
```

---

## 6. Running the Agent in Development Mode

Start the agent worker locally connected to your LiveKit Cloud project:

```bash
# Using uv:
uv run python agent.py dev

# Or with LiveKit CLI:
lk agent dev
```

The agent will connect to your LiveKit Cloud room dispatcher and await incoming room sessions:
```text
Starting Arabic Voice Agent session in room: ...
Agent connected to room and listening for Arabic speech.
```

---

## 7. Connecting Through the Browser (LiveKit Agents Playground)

To test the agent with your browser microphone and speakers:

1. Open the official [LiveKit Agents Playground](https://agents-playground.livekit.io/).
2. Click **Connect** (or paste your LiveKit URL and generate a token with your API Key/Secret).
3. Ensure microphone access is granted in your browser.
4. Select the agent (`arabic-voice-agent`).
5. Speak Arabic into your microphone!

---

## 8. Testing Arabic Voice Conversation

Once connected in the browser, test the conversation flow:

1. **Greeting**:
   - **User**: "السلام عليكم"
   - **Agent**: "وعليكم السلام ورحمة الله! أهلاً بك، كيف يمكنني مساعدتك اليوم؟"

2. **Casual Small Talk**:
   - **User**: "كيف حالك؟"
   - **Agent**: "أنا بخير والحمد لله، شكراً لسؤالك! كيف حالك أنت؟"

3. **Inquiry / Explanation**:
   - **User**: "ما هو الذكاء الاصطناعي؟"
   - **Agent**: Short 1–2 sentence natural Arabic explanation.

4. **Closing**:
   - **User**: "شكراً"
   - **Agent**: "عفواً، على الرحب والسعة!"

5. **Interruption (Barge-in)**:
   - While the agent is responding, start speaking into the microphone.
   - The agent will immediately cut off synthesis, yield the turn, and listen to your new speech.

---

## 9. Running Automated Tests

Run the test suite to verify code structure, prompts, and in-process conversation turns:

```bash
# Run unit & integration tests
uv run pytest -v

# Run lint and format checks
uv run ruff check
uv run ruff format
```

---

## 10. Project Structure

```
arabic-voice-agent/
├── agent.py               # Root CLI entry point
├── prompts.py             # Root prompts shim
├── smoke_test.py          # Standalone Hakim connectivity test
├── pyproject.toml         # Project dependencies (LiveKit, Hakim, Silero, etc.)
├── requirements.txt       # Standard pip dependencies
├── livekit.toml           # LiveKit agent configuration
├── .env.example           # Environment variables template
├── .gitignore             # Git ignore configuration
├── src/
│   ├── __init__.py        # Package initialization
│   ├── agent.py           # Core agent logic, AgentSession, STT/TTS wiring
│   └── prompts.py         # Arabic voice assistant instructions & rules
└── tests/
    └── test_agent.py      # Automated test suite
```

---

## 11. Future Architecture: Telephony & SIP

This agent is structured cleanly on the standard LiveKit `AgentSession` architecture. When transitioning to telephony:
1. Inbound/Outbound calls arrive via LiveKit SIP (`livekit-protocol`).
2. LiveKit creates a standard room session for the caller.
3. The identical `arabic_voice_agent` worker attaches to the room, requiring zero changes to the Arabic STT/LLM/TTS voice pipeline.
