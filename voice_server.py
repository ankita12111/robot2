import asyncio
import websockets
import json
import vosk
import pyaudio
import requests

VOSK_MODEL_PATH = "C:/Users/HP/Downloads/vosk-model-small-en-us-0.15/vosk-model-small-en-us-0.15"
WEBSOCKET_HOST  = "localhost"
WEBSOCKET_PORT  = 8765
OLLAMA_URL      = "http://localhost:11434/api/generate"
OLLAMA_MODEL    = "llama3"

print("[VOSK] Loading model...")
model = vosk.Model(VOSK_MODEL_PATH)
recognizer = vosk.KaldiRecognizer(model, 16000)

audio = pyaudio.PyAudio()
stream = audio.open(
    format=pyaudio.paInt16,
    channels=1,
    rate=16000,
    input=True,
    frames_per_buffer=8192
)
stream.start_stream()
print("[VOSK] Microphone ready!")

SYSTEM_PROMPT = """You are a robot controller AI.
Respond with ONLY the command name, nothing else.

Commands:
- GO_TO_CHAIR1  : go to chair one / first chair
- GO_TO_CHAIR2  : go to chair two / second chair
- GO_TO_BALL1   : go to ball one / first ball
- GO_TO_BALL2   : go to ball two / second ball
- WAVE          : wave hand / say hello
- HAPPY         : be happy / express happiness
- SAD           : be sad / express sadness
- ANGRY         : be angry / express anger
- PATROL        : start patrol / walk between chairs
- STOP_PATROL   : stop patrol / stop patrolling
- STOP          : stop / halt
- UNKNOWN       : anything else

Examples:
"go to chair one" -> GO_TO_CHAIR1
"go to chair 1" -> GO_TO_CHAIR1
"go to cheer one" -> GO_TO_CHAIR1
"go to cheer 1" -> GO_TO_CHAIR1
"go to the first chair" -> GO_TO_CHAIR1
"chair one" -> GO_TO_CHAIR1
"chair 1" -> GO_TO_CHAIR1
"go to chair two" -> GO_TO_CHAIR2
"go to chair 2" -> GO_TO_CHAIR2
"go to cheer two" -> GO_TO_CHAIR2
"go to cheer 2" -> GO_TO_CHAIR2
"whew to cheer to" -> GO_TO_CHAIR2
"cheer to" -> GO_TO_CHAIR2
"chair two" -> GO_TO_CHAIR2
"chair 2" -> GO_TO_CHAIR2
"go to the second chair" -> GO_TO_CHAIR2
"second chair" -> GO_TO_CHAIR2
"go to ball one" -> GO_TO_BALL1
"go to ball 1" -> GO_TO_BALL1
"go to the first ball" -> GO_TO_BALL1
"ball one" -> GO_TO_BALL1
"ball 1" -> GO_TO_BALL1
"go to ball two" -> GO_TO_BALL2
"go to ball 2" -> GO_TO_BALL2
"go to the second ball" -> GO_TO_BALL2
"ball two" -> GO_TO_BALL2
"ball 2" -> GO_TO_BALL2
"wave your hand" -> WAVE
"wave" -> WAVE
"say hello" -> WAVE
"hello" -> WAVE
"hi" -> WAVE
"be happy" -> HAPPY
"feel happy" -> HAPPY
"you are happy" -> HAPPY
"happy" -> HAPPY
"be sad" -> SAD
"feel sad" -> SAD
"you are sad" -> SAD
"sad" -> SAD
"be angry" -> ANGRY
"feel angry" -> ANGRY
"you are angry" -> ANGRY
"angry" -> ANGRY
"start patrol" -> PATROL
"patrol" -> PATROL
"patrol the room" -> PATROL
"walk between chairs" -> PATROL
"stop patrolling" -> STOP_PATROL
"stop patrol" -> STOP_PATROL
"stop" -> STOP
"halt" -> STOP"""

def ask_ollama(text):
    print(f"[OLLAMA] Processing: '{text}'")
    try:
        response = requests.post(OLLAMA_URL, json={
            "model": OLLAMA_MODEL,
            "prompt": f"{SYSTEM_PROMPT}\n\nUser: {text}",
            "stream": False,
            "options": {"temperature": 0, "num_predict": 10}
        }, timeout=30)
        result = response.json()
        command = result["response"].strip().upper()
        command = command.split()[0] if command.split() else "UNKNOWN"
        print(f"[OLLAMA] Command: {command}")
        return command
    except Exception as e:
        print(f"[OLLAMA] Error: {e}")
        return "UNKNOWN"

connected_clients = set()

async def handler(websocket):
    print(f"[WS] Webots connected!")
    connected_clients.add(websocket)
    try:
        async for message in websocket:
            pass
    except websockets.exceptions.ConnectionClosed:
        print("[WS] Webots disconnected.")
    finally:
        connected_clients.discard(websocket)

async def send_command(command):
    if connected_clients:
        msg = json.dumps({"command": command})
        await asyncio.gather(*[c.send(msg) for c in connected_clients])
        print(f"[WS] Sent: {command}")
    else:
        print("[WS] No client connected!")

async def listen_voice():
    print("[VOICE] Listening... say a command!")
    print("[VOICE] Try: 'go to chair one', 'go to ball two', 'be happy', 'patrol'")
    loop = asyncio.get_event_loop()
    VALID = [
        "GO_TO_CHAIR1", "GO_TO_CHAIR2",
        "GO_TO_BALL1",  "GO_TO_BALL2",
        "WAVE", "HAPPY", "SAD", "ANGRY",
        "PATROL", "STOP_PATROL", "STOP"
    ]
    while True:
        data = await loop.run_in_executor(None, stream.read, 4096, False)
        if recognizer.AcceptWaveform(data):
            result = json.loads(recognizer.Result())
            text = result.get("text", "").strip()
            if text and len(text) > 2:
                print(f"[VOICE] Heard: '{text}'")
                command = ask_ollama(text)
                if command in VALID:
                    await send_command(command)
                else:
                    print(f"[VOICE] Unknown: '{text}'")
        await asyncio.sleep(0.01)

async def main():
    print(f"[WS] Server starting on ws://{WEBSOCKET_HOST}:{WEBSOCKET_PORT}")
    async with websockets.serve(handler, WEBSOCKET_HOST, WEBSOCKET_PORT,
                                ping_interval=60, ping_timeout=120):
        print("[WS] Ready! Start Webots now.")
        await listen_voice()

if __name__ == "__main__":
    asyncio.run(main())