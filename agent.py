"""Root entry point forwarding to src.agent."""

from livekit.agents import cli

from src.agent import Assistant, arabic_voice_agent, server

__all__ = ["Assistant", "arabic_voice_agent", "server"]

if __name__ == "__main__":
    cli.run_app(server)
