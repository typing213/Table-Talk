from dotenv import load_dotenv
import asyncio
import random
import time as time_module
from livekit.agents import (
    Agent,
    AgentSession,
    AutoSubscribe,
    JobContext,
    RoomInputOptions,
    WorkerOptions,
    cli,
    function_tool,
)
from livekit.plugins import groq, rime, silero
from livekit.plugins.turn_detector.multilingual import MultilingualModel

load_dotenv()

# Fake restaurant database
RESTAURANT_DB = {
    "pizza hut": {
        "available_times": ["6pm", "6:30pm", "9pm", "9:30pm"],
        "unavailable_times": ["7pm", "7:30pm", "8pm", "8:30pm"],
        "max_party": 8,
    },
    "mcdonald's": {
        "available_times": ["6pm", "7pm", "8pm", "9pm"],
        "unavailable_times": [],
        "max_party": 20,
    },
    "burger king": {
        "available_times": ["6pm", "7pm", "8pm"],
        "unavailable_times": ["9pm"],
        "max_party": 10,
    },
    "domino's": {
        "available_times": ["7pm", "7:30pm", "8pm"],
        "unavailable_times": ["6pm", "6:30pm"],
        "max_party": 6,
    },
    "subway": {
        "available_times": ["6pm", "6:30pm", "7pm", "7:30pm", "8pm"],
        "unavailable_times": [],
        "max_party": 4,
    },
}


def check_fake_availability(restaurant: str, time_slot: str, party_size: int):
    """Returns a realistic availability result based on fake database."""

    name = restaurant.lower().strip()

    # Restaurant not in database — treat as valid, use random logic
    if name not in RESTAURANT_DB:
        roll = random.random()
        if roll < 0.20:
            return {
                "available": False,
                "reason": "fully_booked",
                "message": (
                    f"Sorry, {restaurant} is completely fully booked at "
                    f"{time_slot} on that date. "
                    f"Would you like to try a different time?"
                )
            }
        elif roll < 0.35:
            min_party = max(party_size + 2, 6)
            return {
                "available": False,
                "reason": "only_large_tables",
                "message": (
                    f"Sorry, {restaurant} only has large tables available "
                    f"at {time_slot}, suitable for groups of {min_party} or more. "
                    f"Would you like to try a different time?"
                )
            }
        booking_ref = random.randint(100000, 999999)
        return {
            "available": True,
            "reason": "available",
            "booking_ref": booking_ref,
            "message": (
                f"Great news! A table is available at {restaurant} "
                f"for {party_size} people at {time_slot}. "
                f"Shall I confirm the booking?"
            )
        }

    data = RESTAURANT_DB[name]

    # Party too large
    if party_size > data["max_party"]:
        return {
            "available": False,
            "reason": "party_too_large",
            "message": (
                f"Sorry, {restaurant} can only accommodate up to "
                f"{data['max_party']} people. Your party of {party_size} "
                f"is too large. Would you like to try a different restaurant?"
            )
        }

    # Time explicitly unavailable in database
    time_lower = time_slot.lower().strip()
    if time_lower in data["unavailable_times"]:
        if data["available_times"]:
            suggestion = data["available_times"][0]
            return {
                "available": False,
                "reason": "time_unavailable",
                "message": (
                    f"Sorry, {restaurant} is fully booked at {time_slot}. "
                    f"The earliest available slot is {suggestion}. "
                    f"Would that work for you?"
                )
            }
        else:
            return {
                "available": False,
                "reason": "fully_booked",
                "message": (
                    f"Sorry, {restaurant} is fully booked for the entire evening. "
                    f"Would you like to try a different restaurant?"
                )
            }

    # Random denial — 20% fully booked, 15% large tables only, 65% available
    roll = random.random()

    if roll < 0.20:
        return {
            "available": False,
            "reason": "fully_booked",
            "message": (
                f"Sorry, {restaurant} is completely fully booked at "
                f"{time_slot} on that date. "
                f"Would you like to try a different time or restaurant?"
            )
        }
    elif roll < 0.35:
        min_party = max(party_size + 2, 6)
        return {
            "available": False,
            "reason": "only_large_tables",
            "message": (
                f"Sorry, {restaurant} only has large tables available at "
                f"{time_slot}, suitable for groups of {min_party} or more. "
                f"Your party of {party_size} might be too small. "
                f"Would you like to try a different time?"
            )
        }

    # Available
    booking_ref = random.randint(100000, 999999)
    return {
        "available": True,
        "reason": "available",
        "booking_ref": booking_ref,
        "message": (
            f"Great news! A table is available at {restaurant} "
            f"for {party_size} people at {time_slot}. "
            f"Shall I confirm the booking?"
        )
    }


class RestaurantAgent(Agent):
    def __init__(self):
        super().__init__(
            instructions=(
                "You are a friendly restaurant reservation assistant. "
                "Help users book a table by asking for the restaurant name, "
                "date, time, and party size one at a time. "
                "Once you have all four details, use the check_availability tool. "
                "Keep all responses short — this is a voice call. "
                "If the user changes any detail while you are checking, "
                "acknowledge the change and check again with the new details. "
                "If a time is unavailable, suggest the alternative time given to you. "
                "If the party is too large, suggest a different restaurant. "
                "If fully booked, suggest a different time or restaurant. "
                "Once the user confirms a booking, tell them it is confirmed and "
                "give them the booking reference number provided to you."
            )
        )
        self._pending_request = {}
        self._latest_request = {}
        self._session = None
        self._user_spoke_during_check = False
        self._last_check_announcement = 0  # prevents duplicate "let me check" messages

    @function_tool()
    async def check_availability(
        self,
        restaurant: str,
        date: str,
        time: str,
        party_size: int,
    ) -> str:
        """Check if a table is available at a restaurant.

        Args:
            restaurant: Name of the restaurant
            date: Date for the reservation e.g. 'Saturday'
            time: Time for the reservation e.g. '7pm'
            party_size: Number of people
        """
        # Only say "let me check" once per 6 seconds — prevents duplicates
        now = time_module.time()
        if self._session and (now - self._last_check_announcement) > 6:
            await self._session.say("Let me check availability, one moment.")
            self._last_check_announcement = now

        this_request = {
            "restaurant": restaurant,
            "date": date,
            "time": time,
            "party_size": party_size,
        }
        self._pending_request = this_request.copy()
        self._latest_request = this_request.copy()
        self._user_spoke_during_check = False

        print(f"\n[TOOL] Checking: {this_request} — waiting 4 seconds...\n")

        # Poll every 0.5s to detect user speech mid-wait
        for _ in range(8):
            await asyncio.sleep(0.5)
            if self._user_spoke_during_check:
                print("[TOOL] Request changed — result is STALE, discarding.")
                self._user_spoke_during_check = False
                return (
                    "STALE_RESULT: The user updated their request while checking. "
                    "Do NOT read this result. Confirm the new details with the user "
                    "and check again with the updated information."
                )

        # Query fake database
        result = check_fake_availability(restaurant, time, party_size)

        if result["available"]:
            print(f"[TOOL] Available — booking ref {result['booking_ref']}")
            return (
                result["message"] +
                f" If confirmed, the booking reference will be {result['booking_ref']}."
            )
        else:
            print(f"[TOOL] Not available — reason: {result['reason']}")
            return result["message"]


async def entrypoint(ctx: JobContext):
    await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)
    await ctx.wait_for_participant()

    session = AgentSession(
        stt=groq.STT(model="whisper-large-v3-turbo"),
        llm=groq.LLM(model="openai/gpt-oss-20b"),
        tts=rime.TTS(
            model="mist",
            speaker="cove",
        ),
        vad=silero.VAD.load(),
        turn_detection=MultilingualModel(),
    )

    agent = RestaurantAgent()

    @session.on("user_input_transcribed")
    def on_user_spoke(event):
        if agent._pending_request:
            print(
                f"[STATE] User spoke during tool call: "
                f"'{event.transcript}' — flagging as stale"
            )
            agent._user_spoke_during_check = True

    await session.start(
        room=ctx.room,
        agent=agent,
        room_input_options=RoomInputOptions(),
    )

    agent._session = session

    await session.say(
        "Hey! I'm your restaurant reservation assistant. "
        "Which restaurant would you like to book, and for how many people?"
    )


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))