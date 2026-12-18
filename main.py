import os
import logging
import threading
import json
from datetime import datetime, timezone
from dotenv import load_dotenv
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler
import requests

load_dotenv()

app_token=os.environ.get("SLACK_APP_TOKEN")
bot_token=os.environ.get("SLACK_BOT_TOKEN")
signing_secret=os.environ.get("SLACK_SIGNING_SECRET")
channelmanager_base_url=os.environ.get("CHANNELMANAGER_BASE_URL")
db_path=os.environ.get("DB_PATH", "welcome_db.json")

app=App(token=bot_token, signing_secret=signing_secret)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)

default_message="Welcome to <#{channel}>, <@{user}>, glad you're here!"

db_lock=threading.Lock()

def load_db():
    try:
        with open(db_path) as file:
            return json.load(file)
    except FileNotFoundError:
        return {"version": 1, "channels": {}}

def save_db(data):
    tmp=db_path+".tmp"
    with open(tmp, "w") as file:
        json.dump(data, file, indent=2)
    os.replace(tmp, db_path)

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

    managers=user_is_cm(channel_id)
    if managers is None:
        respond(f"Channel <#{channel_id}> is a private channel. This command can only be used in public channels.")
        return
    elif user_id in managers:
        respond(f"You are a channel manager for the <#{channel_id}>. Only channel managers can use this command.")
    else:
        respond(f"You are not a channel manager for the <#{channel_id}>. Only channel managers can use this command.")
        return

@app.command("/welcome-optin")
def handle_some_command(ack, respond, command, logger):
    ack()
    handle_request(respond, command, logger)

@app.command("/welcome-optout")
def handle_some_command(ack, respond, command, logger):
    ack()
    handle_request(respond, command, logger)

if __name__ == "__main__":
    if app_token:
        SocketModeHandler(app, app_token).start()
    else:
        app.start(port=int(os.environ.get("PORT", 3000)))