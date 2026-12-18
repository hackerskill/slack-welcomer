import os
import logging
from dotenv import load_dotenv
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler
import requests

load_dotenv()

app_token=os.environ.get("SLACK_APP_TOKEN")
bot_token=os.environ.get("SLACK_BOT_TOKEN")
signing_secret=os.environ.get("SLACK_SIGNING_SECRET")
program_base_url=os.environ.get("PROGRAMS_BASE_URL")
channelmanager_base_url=os.environ.get("CHANNELMANAGER_BASE_URL")

app=App(token=bot_token, signing_secret=signing_secret)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

def user_is_cm(channel_id):
    try:
        r=requests.get(f"{channelmanager_base_url}/cman/{channel_id}", timeout=30)
        r.raise_for_status()
        if r.json().get("error"):
            return None
        else:
            return r.json().get("data")
    except requests.RequestException:
        return False

def handle_request(respond, command, logger):
    logger.info(f"Called by {command['user_name']}({command['user_id']}) in channel {command['channel_name']}({command['channel_id']}) using command {command['command']}")
    channel_id=command.get("channel_id")
    user_id=command.get("user_id")

    if user_is_cm(channel_id) is None:
        respond(f"Channel <#{channel_id}> is a private channel. This command can only be used in public channels.")
        return
    elif user_id in user_is_cm(channel_id):
        respond(f"You are a channel manager for the <#{channel_id}>. Only channel managers can use this command.")
        return
    else:
        respond(f"You are not a channel manager for the <#{channel_id}>. Only channel managers can use this command.")

@app.command("/welcome-optin")
def handle_some_command(ack, respond, command, logger):
    ack()
    handle_request(respond, command, logger)

if __name__ == "__main__":
    if app_token:
        SocketModeHandler(app, app_token).start()
    else:
        app.start(port=int(os.environ.get("PORT", 3000)))