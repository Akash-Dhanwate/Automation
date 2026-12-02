import os
import sys
import time
import mimetypes
import requests

from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

GRAPH_URL = "https://graph.facebook.com/v26.0"
POLL_INTERVAL = 3
MAX_PROCESSING_WAIT = 180

VIDEO_PATH =''

CAPTION = """Your Reel caption here

#instagram #reels #content
"""

SHARE_TO_FEED = True

ACCOUNTS = {
    "devorigin.exe": {
        "id": "17841431702510813",
        "token": os.getenv("DEVORIGIN_TOKEN"),
    },
    "sonnu.mp3": {
        "id": "17841480142557357",
        "token": os.getenv("SONNU_TOKEN"),
    },
    "darkvoice.io": {
        "id": "17841471436624504",
        "token": os.getenv("DARKVOICE_TOKEN"),
    },
}

SESSION = requests.Session()
TIMEOUT = (20, 120)


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def api_request(method, url, **kwargs):
    """Send request and provide readable API errors."""

    try:
        response = SESSION.request(
            method,
            url,
            timeout=TIMEOUT,
            **kwargs
        )
    except requests.RequestException as exc:
        raise RuntimeError(f"Network error: {exc}") from exc

    try:
        data = response.json()
    except ValueError:
        data = {"response": response.text[:2000]}

    if not response.ok or "error" in data:
        raise RuntimeError(
            f"HTTP {response.status_code}: {data}"
        )

    return data


def validate_setup(path):
    VIDEO_PATH = path
    if not VIDEO_PATH.is_file():
        raise FileNotFoundError(
            f"Video not found: {VIDEO_PATH.resolve()}"
        )

    file_size = VIDEO_PATH.stat().st_size

    if file_size == 0:
        raise ValueError("Video file is empty.")

    if file_size > 1024 * 1024 * 1024:
        raise ValueError("Video exceeds the 1 GB limit.")

    missing = [
        name for name, account in ACCOUNTS.items()
        if not account["token"]
    ]

    if missing:
        raise ValueError(
            "Missing tokens in .env for: " + ", ".join(missing)
        )

    print(f"Video: {VIDEO_PATH.resolve()}")
    print(f"Size: {file_size / (1024 * 1024):.2f} MB")


# --------------------------------------------------
# STEP 1: CREATE RESUMABLE MEDIA CONTAINER
# --------------------------------------------------

def create_container(account):
    url = f"{GRAPH_URL}/{account['id']}/media"

    payload = {
        "media_type": "REELS",
        "upload_type": "resumable",
        "caption": CAPTION,
        "share_to_feed": str(SHARE_TO_FEED).lower(),
        "access_token": account["token"],
    }

    result = api_request("POST", url, data=payload)

    container_id = result.get("id")
    upload_uri = result.get("uri")

    if not container_id:
        raise RuntimeError(
            f"Container ID missing from response: {result}"
        )

    if not upload_uri:
        raise RuntimeError(
            f"Upload URI missing from response: {result}"
        )

    print(f"Container created: {container_id}")

    return container_id, upload_uri


# --------------------------------------------------
# STEP 2: UPLOAD LOCAL VIDEO
# --------------------------------------------------

def upload_video(account, upload_uri):
    file_size = VIDEO_PATH.stat().st_size

    headers = {
        "Authorization": f"OAuth {account['token']}",
        "offset": "0",
        "file_size": str(file_size),
        "Content-Type": "application/octet-stream",
    }

    print("Uploading local video to Meta...")

    with VIDEO_PATH.open("rb") as video_file:
        result = api_request(
            "POST",
            upload_uri,
            headers=headers,
            data=video_file,
        )

    if result.get("success") is not True:
        raise RuntimeError(
            f"Video upload was not confirmed: {result}"
        )

    print("Video upload accepted.")


# --------------------------------------------------
# STEP 3: WAIT FOR VIDEO PROCESSING
# --------------------------------------------------

def wait_until_ready(account, container_id):
    url = f"{GRAPH_URL}/{container_id}"

    start_time = time.monotonic()

    while time.monotonic() - start_time < MAX_PROCESSING_WAIT:

        result = api_request(
            "GET",
            url,
            params={
                "fields": "status_code,status",
                "access_token": account["token"],
            },
        )

        status = result.get("status_code")

        print(f"Processing status: {status}")

        if status == "FINISHED":
            print("Video is ready to publish.")
            return

        if status in ("ERROR", "EXPIRED"):
            raise RuntimeError(
                f"Instagram processing failed: {result}"
            )

        time.sleep(POLL_INTERVAL)

    raise TimeoutError(
        "Video processing timed out. Check the container status "
        "before attempting another upload."
    )


# --------------------------------------------------
# STEP 4: PUBLISH REEL
# --------------------------------------------------

def publish_reel(account, container_id):
    url = f"{GRAPH_URL}/{account['id']}/media_publish"

    result = api_request(
        "POST",
        url,
        data={
            "creation_id": container_id,
            "access_token": account["token"],
        },
    )

    media_id = result.get("id")

    if not media_id:
        raise RuntimeError(
            f"Publishing response did not contain a media ID: {result}"
        )

    print(f"Published successfully! Media ID: {media_id}")

    return media_id


# --------------------------------------------------
# COMPLETE WORKFLOW FOR ONE ACCOUNT
# --------------------------------------------------

def publish_to_account(username, account):
    print("\n" + "=" * 55)
    print(f"Publishing to @{username}")
    print("=" * 55)

    container_id, upload_uri = create_container(account)

    upload_video(account, upload_uri)

    wait_until_ready(account, container_id)

    media_id = publish_reel(account, container_id)

    return media_id


# --------------------------------------------------
# MAIN: PUBLISH TO ALL THREE ACCOUNTS
# --------------------------------------------------

def main():

# ============================================================
# LOADING THE FUNCTION
# ============================================================
# loop 
    print("Automation Started!!")
    while(True):
        decision = input("Continue = Y | N ")
        if(decision == 'N' | decision == 'n'):
            break;
        path = input("Enter the path :")
    
    validate_setup(path)

    results = {}

    for username, account in ACCOUNTS.items():

        try:
            media_id = publish_to_account(username, account)
            results[username] = {
                "success": True,
                "media_id": media_id,
            }

        except Exception as exc:
            print(f"\nFAILED for @{username}: {exc}")

            results[username] = {
                "success": False,
                "error": str(exc),
            }

    print("\n\nFINAL PUBLISHING REPORT")
    print("=" * 55)

    for username, result in results.items():

        if result["success"]:
            print(f"SUCCESS: @{username} | Media ID: {result['media_id']}")
        else:
            print(f"FAILED: @{username} | {result['error']}")

    successful = sum(
        1 for result in results.values()
        if result["success"]
    )

    print(f"\nPublished: {successful}/{len(ACCOUNTS)} accounts")


if __name__ == "__main__":
    main()
