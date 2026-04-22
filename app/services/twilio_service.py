import asyncio
import json
from .deepgram_service import load_config, sts_connect, sts_receiver, sts_sender
import base64
from fastapi import WebSocket, WebSocketDisconnect
from dotenv import load_dotenv
import os
from twilio.rest import Client

load_dotenv()


def initiate_call(to_number, from_number=None):
    try:
        account_sid = os.getenv("TWILIO_ACCOUNT_SID")
        auth_token = os.getenv("TWILIO_AUTH_TOKEN")

        if not account_sid or not auth_token:
            raise Exception("Failed to load twilio credentials")

        if not from_number:
            from_number = os.getenv("TWILIO_PHONE_NUMBER")

        if not from_number:
            raise Exception(
                "Twilio phone number not found. Provide from_number or set TWILIO_PHONE_NUMBER env variable"
            )

        client = Client(account_sid, auth_token)

        twiml = f"""<?xml version="1.0" encoding="UTF-8"?><Response><Say language="en">This call may be monitored or recorded.</Say><Connect><Stream url="wss://4c3542e0ba62.ngrok-free.app/twilio" /></Connect></Response>"""

        call = client.calls.create(to=to_number, from_=from_number, twiml=twiml)
        print("Call initiated successfully")
        return {
            "success": True,
            "call_sid": call.sid,
            "to": to_number,
            "from": from_number,
            "status": call.status,
            "message": "Call initiated successfully"
        }
    except Exception as e:
        return {
            "success": False,
            "Message": e
        }


async def initiate_call_async(to_number, from_number=None):
    """
    Async wrapper for the initiate_call function
    """
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, initiate_call, to_number, from_number)

async def twilio_receiver(
    twilio_ws: WebSocket, audio_queue: asyncio.Queue, streamsid_queue: asyncio.Queue
):
    BUFFER_SIZE = 20 * 160
    inbuffer = bytearray()

    print("twillo receiver was called", twilio_ws)

    try:
        while True:
            # Receive a message from FastAPI WebSocket
            data_text = await twilio_ws.receive_text()

            print("recieved from twilio", data_text)
            data = json.loads(data_text)
            event = data.get("event")

            if event == "start":
                print("Got our stream ID")
                streamsid = data["start"]["streamSid"]
                print(f"Adding stream id {streamsid} to the queue")
                streamsid_queue.put_nowait(streamsid)

            elif event == "connected":
                continue

            elif event == "media":
                media = data["media"]
                chunk = base64.b64decode(media["payload"])
                if media.get("track") == "inbound":
                    inbuffer.extend(chunk)

            elif event == "stop":
                print("Received stop event")
                break

            # Send audio in fixed-size chunks to the audio queue
            while len(inbuffer) >= BUFFER_SIZE:
                chunk = inbuffer[:BUFFER_SIZE]
                audio_queue.put_nowait(chunk)
                inbuffer = inbuffer[BUFFER_SIZE:]

    except WebSocketDisconnect:
        print("Twilio WebSocket disconnected")
    except Exception as e:
        print(f"Twilio receiver error: {e}")


async def twilio_handler(twilio_ws):
    print("Running twilio handler")
    audio_queue = asyncio.Queue()
    streamsid_queue = asyncio.Queue()

    async with sts_connect() as sts_ws:
        config_message = load_config()

        await sts_ws.send(json.dumps(config_message))

        await asyncio.wait(
            [
                asyncio.ensure_future(sts_sender(sts_ws, audio_queue)),
                asyncio.ensure_future(sts_receiver(sts_ws, twilio_ws, streamsid_queue)),
                asyncio.ensure_future(
                    twilio_receiver(twilio_ws, audio_queue, streamsid_queue)
                ),
            ]
        )
