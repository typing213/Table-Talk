from flask import Flask, jsonify, send_from_directory
from livekit.api import AccessToken, VideoGrants
import os
import uuid
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__, static_folder='static')


@app.route('/')
def index():
    return send_from_directory('static', 'index.html')


@app.route('/token')
def get_token():
    room_name = f"reservation-{uuid.uuid4().hex[:8]}"
    identity = f"user-{uuid.uuid4().hex[:6]}"

    token = (
        AccessToken(
            api_key=os.getenv('LIVEKIT_API_KEY'),
            api_secret=os.getenv('LIVEKIT_API_SECRET')
        )
        .with_grants(VideoGrants(room_join=True, room=room_name))
        .with_identity(identity)
        .to_jwt()
    )

    return jsonify({
        'token': token,
        'url': os.getenv('LIVEKIT_URL'),
        'room': room_name
    })


if __name__ == '__main__':
    # Fetch Render's assigned PORT or default to 5000 locally
    port = int(os.getenv('PORT', 5000))
    # Bind to 0.0.0.0 so Render can route external web traffic
    app.run(host='0.0.0.0', port=port)