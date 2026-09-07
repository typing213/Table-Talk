# RIME_EVIDENCE.md

## Hard Voice Claim
The agent maintains conversation continuity during slow tool calls.
If the user changes their request while the agent is checking
availability (4 second simulated delay), the stale result is
detected and discarded. The agent never speaks outdated information.

## Acceptance Test
While check_availability tool is running (4s delay), the user
interrupts with a changed detail. The system must:
1. Keep mic session active during the tool call
2. Capture the new information mid-wait
3. Detect the pending result is now stale
4. Never speak the stale result
5. Acknowledge the change and recheck with new details

## Procedure
1. Start agent: `python agent.py dev`
2. Start server: `python server.py`
3. Open http://localhost:5000
4. Click Start Reservation
5. Say: "Book Pizza Hut for 4 people this Saturday at 7pm"
6. While agent says "one moment", immediately say: "Actually make it 6 people"
7. Observe terminal logs and agent response

## Result
- [X] Mic stayed active during tool call
- [X] New party size captured mid-wait
- [X] Terminal showed: [STATE] User spoke during tool call — flagging as stale
- [X] Terminal showed: [TOOL] Request changed — result is STALE, discarding
- [X] Agent did not speak old result
- [X] Agent rechecked with new details

## Rime Configuration
- Model: mist
- Speaker: cove
- Language: en-US
- Transport: LiveKit WebSocket

## Limitations
- Delay is simulated (4s sleep), not a real database
- Handles one mid-wait interruption at a time
- Works best with clear speech in quiet environment