import os
import requests
from flask import Flask, request, redirect, session, render_template
from urllib.parse import urlencode
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.urandom(24)  # Needed for sessions

CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID")
CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET")
REDIRECT_URI = os.getenv("SPOTIFY_REDIRECT_URI")
SCOPE = "playlist-modify-public playlist-modify-private"

# --- Step 1: Home page ---
@app.route("/")
def index():
    return render_template("index.html")

# --- Step 2: Login route ---
@app.route("/login")
def login():
    auth_url = "https://accounts.spotify.com/authorize"
    params = {
        "client_id": CLIENT_ID,
        "response_type": "code",
        "redirect_uri": REDIRECT_URI,
        "scope": SCOPE
    }
    return redirect(f"{auth_url}?{urlencode(params)}")

# --- Step 3: Spotify callback ---
@app.route("/callback")
def callback():
    code = request.args.get("code")
    token_url = "https://accounts.spotify.com/api/token"
    payload = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": REDIRECT_URI,
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET
    }
    response = requests.post(token_url, data=payload)
    tokens = response.json()
    session["access_token"] = tokens["access_token"]
    session["refresh_token"] = tokens["refresh_token"]
    return redirect("/upload")

# --- Step 4: Upload TXT page ---
@app.route("/upload", methods=["GET", "POST"])
def upload():
    if "access_token" not in session:
        return redirect("/login")  # Force login if not authenticated

    if request.method == "POST":
        if "file" not in request.files:
            return "No file uploaded", 400
        file = request.files["file"]
        if file.filename == "":
            return "Empty file name", 400

        # Parse songs from TXT
        lines = file.read().decode("utf-8").splitlines()
        tracks = []
        for line in lines:
            if " - " in line:
                title, artist = line.split(" - ", 1)
                track_id = search_track(title.strip(), artist.strip())
                if track_id:
                    tracks.append(f"spotify:track:{track_id}")

        if not tracks:
            return "No valid tracks found in file", 400

        # Create playlist and add tracks
        playlist_name = "Gym"
        playlist_id = create_playlist(playlist_name)
        add_tracks_to_playlist(playlist_id, tracks)

        # Render success page AFTER upload
        return render_template(
            "success.html",
            track_count=len(tracks),
            playlist_name=playlist_name,
            playlist_id=playlist_id
        )

    # GET request → show upload form
    return render_template("upload.html")


# --- Helper: Search for a track ---
def search_track(title, artist):
    url = "https://api.spotify.com/v1/search"
    headers = {"Authorization": f"Bearer {session['access_token']}"}
    query = f'track:"{title}" artist:"{artist}"'
    params = {"q": query, "type": "track", "limit": 1}
    response = requests.get(url, headers=headers, params=params).json()
    tracks = response.get("tracks", {}).get("items", [])
    if tracks:
        return tracks[0]["id"]
    return None

# --- Helper: Create playlist ---
def create_playlist(name):
    headers = {"Authorization": f"Bearer {session['access_token']}"}
    user_id = requests.get("https://api.spotify.com/v1/me", headers=headers).json()["id"]

    payload = {"name": name, "description": "Generated from TXT file", "public": True}
    response = requests.post(f"https://api.spotify.com/v1/users/{user_id}/playlists", json=payload, headers=headers).json()
    return response["id"]

# --- Helper: Add tracks to playlist ---
def add_tracks_to_playlist(playlist_id, tracks):
    headers = {"Authorization": f"Bearer {session['access_token']}"}
    url = f"https://api.spotify.com/v1/playlists/{playlist_id}/tracks"
    for i in range(0, len(tracks), 100):
        chunk = tracks[i:i+100]
        requests.post(url, json={"uris": chunk}, headers=headers)

if __name__ == "__main__":
    app.run(debug=True)
