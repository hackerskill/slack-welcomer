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

bot_user_id=app.client.auth_test()["user_id"]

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

def verify_request(respond, command, logger):
    logger.info(f"Called by {command['user_name']}({command['user_id']}) in channel {command['channel_name']}({command['channel_id']}) using command {command['command']}")
    channel_id=command.get("channel_id")
    user_id=command.get("user_id")

    managers=user_is_cm(channel_id)
    if managers is None:
        respond(f"Channel <#{channel_id}> is a private channel. This command can only be used in public channels.")
        return False
    elif user_id in managers:
        return True
    else:
        respond(f"You are not a channel manager for the <#{channel_id}>. Only channel managers can use this command.")
        return False

def handle_optin(respond, command, logger):
    channel_id=command.get("channel_id")
    user_id=command.get("user_id")

    custom=command.get("text", "").strip()

    with db_lock:
        db=load_db()
        if channel_id not in db.get("channels", {}):
            if custom:
                db["channels"][channel_id]={"enabled": True, "opted_in_by": user_id, "last_updated": datetime.now(timezone.utc).isoformat(), "message": custom}
            else:
                db["channels"][channel_id]={"enabled": True, "opted_in_by": user_id, "last_updated": datetime.now(timezone.utc).isoformat(), "message": default_message}
            save_db(db)
            respond(f"Welcome messages have been enabled for <#{channel_id}>.")
        else:
            if db["channels"][channel_id]["enabled"]:
                if custom==db.get("channels", {}).get(channel_id, {}).get("message"):
                    respond(f"Welcome message for <#{channel_id}> are already enabled with same message.")
                elif custom=="":
                    respond(f"Welcome message for <#{channel_id}> are already enabled. To update the message, provide a new message after the command.")
                else:
                    db["channels"][channel_id]["message"]=custom
                    db["channels"][channel_id]["last_updated"]=datetime.now(timezone.utc).isoformat()
                    save_db(db)
                    respond(f"Welcome message for <#{channel_id}> has been updated.")
            else:
                db["channels"][channel_id]["enabled"]=True
                db["channels"][channel_id]["opted_in_by"]=user_id
                db["channels"][channel_id]["last_updated"]=datetime.now(timezone.utc).isoformat()
                if custom:
                    db["channels"][channel_id]["message"]=custom
                save_db(db)
                respond(f"Welcome messages have been enabled for <#{channel_id}>.")

def handle_optout(respond, command, logger):
    channel_id=command.get("channel_id")
    user_id=command.get("user_id")

    with db_lock:
        db=load_db()
        if channel_id not in db.get("channels", {}):
            respond(f"Welcome messages are already disabled for <#{channel_id}>.")
        else:
            if not db["channels"][channel_id]["enabled"]:
                respond(f"Welcome messages are already disabled for <#{channel_id}>.")
            else:
                db["channels"][channel_id]["enabled"]=False
                db["channels"][channel_id]["opted_in_by"]=user_id
                db["channels"][channel_id]["last_updated"]=datetime.now(timezone.utc).isoformat()
                save_db(db)
                respond(f"Welcome messages have been disabled for <#{channel_id}>.")

@app.command("/welcome-optin")
def handle_some_command(ack, respond, command, logger, client):
    ack()
    channel_id=command.get("channel_id")
    client.conversations_join(channel=channel_id)
    if not verify_request(respond, command, logger):
        return

    handle_optin(respond, command, logger)

@app.command("/welcome-optout")
def handle_some_command(ack, respond, command, logger):
    ack()
    if not verify_request(respond, command, logger):
        return

    handle_optout(respond, command, logger)

@app.event("member_joined_channel")
def on_join(event, client):
    channel=event["channel"]
    user=event["user"]

    if user==bot_user_id:
        return
    with db_lock:
        file=load_db()["channels"].get(channel)
    if not file:
        return
    text=file["message"].replace("{user}", user).replace("{channel}", channel)
    client.chat_postMessage(channel=channel, text=text)

if __name__ == "__main__":
    if app_token:
        SocketModeHandler(app, app_token).start()
    else:
        app.start(port=int(os.environ.get("PORT", 3000)))