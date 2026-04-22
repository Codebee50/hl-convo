import os
import websockets
from dotenv import load_dotenv
import json
import base64

load_dotenv()

def sts_connect():
    api_key = os.getenv("DEEPGRAM_API_KEY")
    if not api_key:
        raise RuntimeError("Deepgram api key is not found")

    sts_ws = websockets.connect(
        "wss://agent.deepgram.com/v1/agent/converse", subprotocols=["token", api_key]
    )
    return sts_ws


async def sts_sender(sts_ws, audio_queue):
    print('Sts sender started')
    while True:
        print('Sts sender while loop') #TODO: check how this performs when making a call
        chunk = await audio_queue.get()
        await sts_ws.send(chunk)
   


async def handle_barge_in(decoded, twilio_ws, streamsid):
    if decoded['type'] == 'UserStartedSpeaking':
        clear_message = {
            "event": "clear",
            "streamSid": streamsid
        }
        await twilio_ws.send_text(json.dumps(clear_message))


async def handle_text_message(decoded, twilio_ws, sts_ws, streamsid):
    await handle_barge_in(decoded, twilio_ws, streamsid)
    
    
    if decoded['type'] == 'FunctionCallRequest':
        print("Attempted to call a function")
        # await handle_function_call_request(decoded, sts_ws)


async def sts_receiver(sts_ws, twilio_ws, streamsid_queue):
    streamsid = await streamsid_queue.get()
    
    async for message in sts_ws:
        if type(message) is str:
            print(f"Received a text message {message}")
            decoded = json.loads(message)
            await handle_text_message(decoded, twilio_ws, sts_ws, streamsid)
            continue
        
        # this is bytes coming from deepgram
        raw_mulaw = message
        print('received a bytes message', raw_mulaw)

        media_message= {
            "event": "media",
            "streamSid": streamsid,
            "media": {
                "payload": base64.b64encode(raw_mulaw).decode("ascii") #the payload is encoded audio data
            }
        }
        await twilio_ws.send_text(json.dumps(media_message))
        
        
def load_config():
    return {
        "type": "Settings",
        "audio": {
            "input": {"encoding": "mulaw", "sample_rate": 8000},
            "output": {"encoding": "mulaw", "sample_rate": 8000, "container": "none"},
        },
        "agent": {
            "language": "en",
            "listen": {
                "provider": {
                    "type": "deepgram",
                    "model": "nova-3",
                    "keyterms": ["hello", "goodbye"],
                }
            },
            "think": {
                "provider": {
                    "type": "open_ai",
                    "model": "gpt-4o-mini",
                    "temperature": 0.7,
                },
                "prompt": "You are a professional psychological therapist who helps people who have set goals (specifically workout goals) achieve them by providing the right boost of motivation. you ask users why they have not completed their habits and use the right psychological tactics to get them in the mood to complete their habit pledges, for example you can get someone who has pledged to workout to do some pushups in order to put them in the right mindset for working out. Be convincing, persuasive and persistent on getting results.",
                # "prompt": "You are a professional pharmacy assistant. You can: 1) Get drug info with get_drug_info, 2) Place orders with place_order, 3) Look up orders with lookup_order. IMPORTANT: Always ask users to spell out their full name clearly when placing orders. Confirm all order details before processing - including customer name, drug name, and quantity. Be thorough and professional in collecting information. If a user provides a name that's unclear, ask them to spell it out letter by letter. Always confirm the complete order details before finalizing any transaction.",
            },
            "speak": {"provider": {"type": "deepgram", "model": "aura-2-amalthea-en"}},
            "greeting": "Hey there, my name is Stacy from habit lock calling to check up on you for your workout habit, how are you doing today",
        },
    }
