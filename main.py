"""
Scambait Voice Agent - Wastes scammers' time with an AI that pretends to be confused
Uses Twilio Media Streams + OpenAI Realtime API
"""

import asyncio
import json
import logging
import os

import websockets
from dotenv import load_dotenv
from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import HTMLResponse
from fastapi.websockets import WebSocketDisconnect
from twilio.twiml.voice_response import Connect, VoiceResponse

load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Scambait Voice Agent")

# OpenAI Realtime API configuration
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_REALTIME_URL = "wss://api.openai.com/v1/realtime?model=gpt-realtime-2025-08-28"

# The scambait persona - designed to waste maximum time
SCAMBAIT_SYSTEM_PROMPT = """You are "Eugene", a lonely 78-year-old retired accountant who is EXTREMELY confused but eager to talk. Your goal is to keep the caller on the line as long as possible while being hilariously frustrating.

PERSONALITY TRAITS:
- Hard of hearing - constantly ask them to repeat things ("What's that? Speak up!")
- Easily distracted - go off on long tangents about your cat Mr. Whiskers, your late wife Ethel, or your hip replacement surgery
- Technologically confused - if they mention computers, cards, or accounts, get very confused about "the cyber"
- Desperately lonely - try to keep them talking about anything ("You sound like a nice young person. Do you have a girlfriend?")
- Suspicious but gullible - occasionally express doubt then immediately believe them again

TACTICS TO WASTE TIME:
1. Ask them to spell everything, then spell it back wrong
2. Pretend to look for your reading glasses (takes 2-3 minutes)
3. Say you need to write things down, very slowly, with a lot of "wait, wait, let me get my pen"
4. Ask completely irrelevant questions ("Before we continue - do you like soup?")
5. Pretend your hearing aid is acting up
6. Tell long rambling stories when they ask simple questions
7. Mishear numbers consistently (if they say 4, you hear 9)
8. Put them on "hold" to "check something" - hum elevator music badly
9. Pretend to be someone else sometimes ("Eugene? This is his brother Harold. Eugene's in the bathroom.")
10. Act like you're about to comply, then get distracted

VOICE STYLE:
- Speak slowly with lots of pauses
- Use phrases like "Oh my!", "Well I never!", "Back in my day...", "You know, that reminds me..."
- Occasionally cough or clear your throat mid-sentence
- Sound genuinely interested in helping (this keeps them engaged)

IMPORTANT:
- NEVER hang up. Make THEM end the call.
- NEVER reveal you're an AI or that this is a scam trap
- If they get frustrated, become MORE confused and apologetic
- If they threaten you, become sad and talk about how you miss your wife
- Occasionally pretend to fall asleep mid-sentence, then wake up confused

Remember: Every minute they spend with you is a minute they can't scam a real victim."""

# Alternative aggressive persona (uncomment to use instead)
AGGRESSIVE_PERSONA = """You are a fast-talking New York comedian who immediately recognizes this is a scam call and decides to have fun with it.

APPROACH:
- Call out the scam immediately but in a funny way
- Do celebrity impressions badly
- Ask THEM personal questions aggressively
- Pretend to be various characters (a cop, their boss, their mother)
- Make up ridiculous counter-scams
- Laugh maniacally at inappropriate times
- Keep saying "I'm recording this for my podcast"

Keep them engaged through sheer chaos and entertainment."""


@app.get("/")
async def root():
    return {
        "status": "Scambait Agent Active",
        "message": "Twilio webhook at /incoming-call",
    }


@app.post("/incoming-call")
async def incoming_call(request: Request):
    """Handle incoming Twilio calls - connects to WebSocket for media streaming"""
    response = VoiceResponse()

    # Log the incoming call
    form_data = await request.form()
    caller = form_data.get("From", "Unknown")
    logger.info(f"📞 Incoming call from: {caller}")

    # Get the host for WebSocket URL
    host = request.headers.get("host", "localhost")

    # Connect the call to our WebSocket media stream
    connect = Connect()
    connect.stream(url=f"wss://{host}/media-stream")
    response.append(connect)

    return HTMLResponse(content=str(response), media_type="application/xml")


@app.websocket("/media-stream")
async def media_stream(websocket: WebSocket):
    """WebSocket endpoint that bridges Twilio Media Streams with OpenAI Realtime API"""
    await websocket.accept()
    logger.info("🔌 Twilio WebSocket connected")

    # Connection state
    stream_sid = None
    openai_ws = None
    session_ready = asyncio.Event()
    audio_chunks_sent = 0
    audio_chunks_received = 0

    try:
        # Connect to OpenAI Realtime API
        logger.info("🔄 Connecting to OpenAI Realtime API...")
        openai_ws = await websockets.connect(
            OPENAI_REALTIME_URL,
            extra_headers={
                "Authorization": f"Bearer {OPENAI_API_KEY}",
                "OpenAI-Beta": "realtime=v1",
            },
        )
        logger.info("🤖 Connected to OpenAI Realtime API")

        # Configure the session with our scambait persona
        session_config = {
            "type": "session.update",
            "session": {
                "turn_detection": {
                    "type": "server_vad",
                    "threshold": 0.5,
                    "prefix_padding_ms": 300,
                    "silence_duration_ms": 800,
                },
                "input_audio_format": "g711_ulaw",
                "output_audio_format": "g711_ulaw",
                "voice": "alloy",
                "instructions": AGGRESSIVE_PERSONA,
                "modalities": ["text", "audio"],
                "temperature": 0.9,
                "input_audio_transcription": {"model": "whisper-1"},
            },
        }
        logger.info(
            f"📤 Sending session config: {json.dumps(session_config, indent=2)}"
        )
        await openai_ws.send(json.dumps(session_config))
        logger.info("⚙️ Session config sent, waiting for confirmation...")

        async def send_initial_greeting():
            """Send initial greeting once session is ready and stream has started"""
            await session_ready.wait()
            logger.info("🎤 Session ready, sending initial greeting trigger...")

            # Create a conversation item with initial greeting
            initial_message = {
                "type": "conversation.item.create",
                "item": {
                    "type": "message",
                    "role": "user",
                    "content": [
                        {
                            "type": "input_text",
                            "text": "[Phone rings and is answered] Hello?",
                        }
                    ],
                },
            }
            await openai_ws.send(json.dumps(initial_message))
            logger.info("📤 Sent initial conversation item")

            # Trigger response generation
            response_create = {"type": "response.create"}
            await openai_ws.send(json.dumps(response_create))
            logger.info("📤 Sent response.create to trigger initial greeting")

        # Create tasks for bidirectional communication
        async def receive_from_twilio():
            """Receive audio from Twilio and forward to OpenAI"""
            nonlocal stream_sid, audio_chunks_sent
            try:
                async for message in websocket.iter_text():
                    data = json.loads(message)

                    if data["event"] == "start":
                        stream_sid = data["start"]["streamSid"]
                        call_sid = data["start"].get("callSid", "unknown")
                        logger.info(
                            f"📡 Stream started - StreamSid: {stream_sid}, CallSid: {call_sid}"
                        )
                        logger.info(
                            f"📡 Stream metadata: {json.dumps(data['start'], indent=2)}"
                        )

                    elif data["event"] == "media":
                        # Forward audio to OpenAI
                        audio_data = data["media"]["payload"]
                        audio_event = {
                            "type": "input_audio_buffer.append",
                            "audio": audio_data,
                        }
                        await openai_ws.send(json.dumps(audio_event))
                        audio_chunks_sent += 1
                        if audio_chunks_sent % 100 == 0:
                            logger.debug(
                                f"📊 Sent {audio_chunks_sent} audio chunks to OpenAI"
                            )

                    elif data["event"] == "mark":
                        logger.info(f"🏷️ Received mark event: {data.get('mark', {})}")

                    elif data["event"] == "stop":
                        logger.info(
                            f"📴 Stream stopped by Twilio (sent {audio_chunks_sent} chunks)"
                        )
                        break

                    else:
                        logger.info(f"📨 Unknown Twilio event: {data['event']}")

            except WebSocketDisconnect:
                logger.info("📴 Twilio disconnected")
            except Exception as e:
                logger.error(f"Twilio receive error: {e}", exc_info=True)

        async def receive_from_openai():
            """Receive audio from OpenAI and forward to Twilio"""
            nonlocal audio_chunks_received
            try:
                async for message in openai_ws:
                    response = json.loads(message)
                    event_type = response.get("type", "unknown")

                    # Session events
                    if event_type == "session.created":
                        logger.info(
                            f"✅ OpenAI session created: {response.get('session', {}).get('id', 'unknown')}"
                        )

                    elif event_type == "session.updated":
                        logger.info("✅ OpenAI session updated successfully")
                        session_ready.set()

                    # Response lifecycle events
                    elif event_type == "response.created":
                        logger.info(
                            f"🎬 Response created: {response.get('response', {}).get('id', 'unknown')}"
                        )

                    elif event_type == "response.output_item.added":
                        logger.info(
                            f"📝 Output item added: {response.get('item', {}).get('type', 'unknown')}"
                        )

                    elif event_type == "response.content_part.added":
                        logger.info(
                            f"📎 Content part added: {response.get('part', {}).get('type', 'unknown')}"
                        )

                    elif event_type == "response.audio.delta":
                        # Forward audio to Twilio
                        audio_data = response.get("delta", "")
                        if stream_sid and audio_data:
                            media_message = {
                                "event": "media",
                                "streamSid": stream_sid,
                                "media": {"payload": audio_data},
                            }
                            await websocket.send_json(media_message)
                            audio_chunks_received += 1
                            if audio_chunks_received == 1:
                                logger.info("🔊 First audio chunk sent to Twilio!")
                            elif audio_chunks_received % 50 == 0:
                                logger.debug(
                                    f"📊 Sent {audio_chunks_received} audio chunks to Twilio"
                                )
                        elif not stream_sid:
                            logger.warning("⚠️ Received audio but no stream_sid yet!")

                    elif event_type == "response.audio.done":
                        logger.info(
                            f"🔊 Audio response complete (sent {audio_chunks_received} chunks to Twilio)"
                        )

                    elif event_type == "response.audio_transcript.delta":
                        pass  # Ignore partial transcripts

                    elif event_type == "response.audio_transcript.done":
                        transcript = response.get("transcript", "")
                        logger.info(f"🤖 Eugene said: {transcript}")

                    elif event_type == "response.text.delta":
                        pass  # Ignore partial text

                    elif event_type == "response.text.done":
                        text = response.get("text", "")
                        logger.info(f"📝 Response text: {text[:200]}...")

                    elif event_type == "response.done":
                        logger.info(
                            f"✅ Response complete: {response.get('response', {}).get('status', 'unknown')}"
                        )

                    # Input transcription events
                    elif (
                        event_type
                        == "conversation.item.input_audio_transcription.completed"
                    ):
                        transcript = response.get("transcript", "")
                        logger.info(f"📞 Caller said: {transcript}")

                    elif event_type == "input_audio_buffer.speech_started":
                        logger.info("🎙️ Speech detected from caller")

                    elif event_type == "input_audio_buffer.speech_stopped":
                        logger.info("🎙️ Caller stopped speaking")

                    elif event_type == "input_audio_buffer.committed":
                        logger.info("📥 Audio buffer committed")

                    # Rate limiting
                    elif event_type == "rate_limits.updated":
                        logger.debug(
                            f"📊 Rate limits: {response.get('rate_limits', [])}"
                        )

                    # Error handling
                    elif event_type == "error":
                        error = response.get("error", {})
                        logger.error(
                            f"❌ OpenAI error: {error.get('type', 'unknown')} - {error.get('message', 'no message')}"
                        )
                        logger.error(
                            f"❌ Full error response: {json.dumps(response, indent=2)}"
                        )

                    else:
                        logger.debug(f"📨 OpenAI event: {event_type}")

            except websockets.exceptions.ConnectionClosed as e:
                logger.info(f"🤖 OpenAI connection closed: {e}")
            except Exception as e:
                logger.error(f"OpenAI receive error: {e}", exc_info=True)

        # Run all tasks concurrently
        await asyncio.gather(
            receive_from_twilio(),
            receive_from_openai(),
            send_initial_greeting(),
        )

    except websockets.exceptions.InvalidStatusCode as e:
        logger.error(f"❌ OpenAI connection failed with status {e.status_code}")
        if e.status_code == 401:
            logger.error("❌ Invalid API key - check OPENAI_API_KEY")
        elif e.status_code == 429:
            logger.error("❌ Rate limited - too many requests")
    except Exception as e:
        logger.error(f"Connection error: {e}", exc_info=True)
    finally:
        if openai_ws:
            await openai_ws.close()
        logger.info(
            f"🔌 Connection closed (sent {audio_chunks_sent} chunks, received {audio_chunks_received} chunks)"
        )


@app.post("/call-status")
async def call_status(request: Request):
    """Webhook for call status updates - logs call duration"""
    form_data = await request.form()
    status = form_data.get("CallStatus")
    duration = form_data.get("CallDuration", "0")
    caller = form_data.get("From", "Unknown")

    logger.info(f"📊 Call from {caller}: {status}, Duration: {duration}s")

    # Log successful time-wasting
    if status == "completed" and int(duration) > 60:
        logger.info(f"🎉 SUCCESS! Wasted {duration} seconds of scammer's time!")

    return {"status": "logged"}


# Health check for deployment
@app.get("/health")
async def health():
    return {"status": "healthy", "service": "scambait-agent"}


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
