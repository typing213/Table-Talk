# TableTalk — Voice Restaurant Reservation Bot
Co-built by [Vedant Prajapati](https://github.com/vedant1531) and [@typing213](https://github.com/typing213) during the Rime × DataForge Hackathon.

## What it does
A voice-native restaurant reservation assistant that stays responsive
during slow tool calls. Built for the Rime x DataForge Hackathon.

## Hard Voice Problem Solved
Conversation continuity during tool work — the bot keeps listening
while checking availability. If the user changes their request mid-wait,
stale results are detected and discarded automatically.

## Architecture
User mic → Groq Whisper STT → Groq GPT-OSS-20B LLM → Rime Mist TTS → Speaker
Transport: LiveKit WebSocket
Frontend: Flask + HTML/JS

## Rime Configuration
- Model: mist
- Speaker: cove
- Language: en-US
- Endpoint: standard WebSocket

## Setup Instructions

### 1. Install dependencies
pip install "livekit-agents[openai,rime,silero,turn-detector]" python-dotenv livekit-plugins-groq livekit-plugins-rime flask livekit-api

### 2. Create .env file
LIVEKIT_URL=your_livekit_url
LIVEKIT_API_KEY=your_key
LIVEKIT_API_SECRET=your_secret
GROQ_API_KEY=your_groq_key
RIME_API_KEY=your_rime_key

### 3. Download model files
python -m livekit.agents download-files

### 4. Run the agent (Terminal 1)
python agent.py dev

### 5. Run the web server (Terminal 2)
python server.py

### 6. Open the app
http://localhost:5000

## Known Limitations
- Availability check is simulated with a 4 second delay
- Handles one mid-wait interruption at a time
- Requires clear microphone input
