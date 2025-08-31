import logging
from dotenv import load_dotenv
from livekit import agents
from livekit.agents import AgentSession, Agent, RoomInputOptions

from prompts import AGENT_INSTRUCTION, SESSION_INSTRUCTION
from tools import (
    get_item_location,
    get_item_quantity,
    search_by_description,
    search_by_filters,
    update_quantity,   # optional
    get_item_details,
    get_item_price,
)

try:
    from livekit.plugins import google, noise_cancellation
except ImportError:
    from livekit_plugins import google, noise_cancellation
      # type: ignore

# Quiet logs
logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
)
load_dotenv()


class Assistant(Agent):
    def __init__(self) -> None:
        super().__init__(
            instructions=AGENT_INSTRUCTION,
            llm=google.beta.realtime.RealtimeModel(  # type: ignore[attr-defined]
                voice="Aoede",
                temperature=0.6,
            ),
            tools=[
                get_item_location,
                get_item_quantity,
                search_by_description,
                search_by_filters,
                update_quantity,
                get_item_details,
                get_item_price,
            ],
        )


async def entrypoint(ctx: agents.JobContext):
    await ctx.connect()
    session = AgentSession()
    await session.start(
        room=ctx.room,
        agent=Assistant(),
        room_input_options=RoomInputOptions(
            video_enabled=False,
            noise_cancellation=noise_cancellation.BVC(),
        ),
    )
    # Optional: send a short intro message through voice
    await session.generate_reply(instructions=SESSION_INSTRUCTION)


if __name__ == "__main__":
    agents.cli.run_app(agents.WorkerOptions(entrypoint_fnc=entrypoint))
