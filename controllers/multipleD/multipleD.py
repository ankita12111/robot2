import sys
import os
import math
import asyncio
import websockets
import json
import threading
import pyttsx3
from controller import Robot, Motion

robot = Robot()
TIME_STEP = int(robot.getBasicTimeStep())

# =========================================
# TEXT TO SPEECH
# =========================================
def speak(text):
    print(f"[SPEAK] {text}")
    def _speak():
        try:
            e = pyttsx3.init()
            e.setProperty('rate', 150)
            e.setProperty('volume', 1.0)
            e.say(text)
            e.runAndWait()
            e.stop()
        except Exception as ex:
            print(f"[SPEAK ERROR] {ex}")
    t = threading.Thread(target=_speak, daemon=True)
    t.start()
    t.join(timeout=5)

def step(n=1):
    for _ in range(n):
        if robot.step(TIME_STEP) == -1:
            sys.exit(0)

def settle(frames=20):
    step(frames)

gps = robot.getDevice("gps")
gps.enable(TIME_STEP)

NUMBER_OF_JOINTS = 22
MOTOR_NAMES = [
    "HeadPitch", "HeadYaw",
    "LShoulderPitch", "LShoulderRoll", "LElbowYaw", "LElbowRoll",
    "RShoulderPitch", "RShoulderRoll", "RElbowYaw", "RElbowRoll",
    "LHipYawPitch", "LHipRoll", "LHipPitch", "LKneePitch", "LAnklePitch", "LAnkleRoll",
    "RHipYawPitch", "RHipRoll", "RHipPitch", "RKneePitch", "RAnklePitch", "RAnkleRoll",
]
motors = [robot.getDevice(name) for name in MOTOR_NAMES]
STABLE_LEGS = [
    0.0, -0.03, -0.50, 1.05, -0.55, 0.03,
    0.0, -0.03, -0.50, 1.05, -0.55, 0.03,
]

def movement_decomposition(target, duration):
    n_steps = max(1, int(duration * 1000 / TIME_STEP))
    current_pos = [motors[i].getTargetPosition() for i in range(NUMBER_OF_JOINTS)]
    step_diff = [(target[i] - current_pos[i]) / n_steps for i in range(NUMBER_OF_JOINTS)]
    for _ in range(n_steps):
        for j in range(NUMBER_OF_JOINTS):
            current_pos[j] += step_diff[j]
            motors[j].setPosition(current_pos[j])
        step()

def stand_up(duration=3.0):
    target = [0.0, 0.0, 1.5, 0.2, -1.4, -0.5, 1.5, -0.2, 1.4, 0.5] + STABLE_LEGS
    movement_decomposition(target, duration)

def wave_hand():
    speak("Hello there!")
    print("[ACTION] Waving hand...")
    arm_up = [0.0, 0.0, 1.5, 0.2, -1.4, -0.5, -1.5, -0.2, 1.4, 0.5] + STABLE_LEGS
    movement_decomposition(arm_up, 2.0)
    start_time = robot.getTime()
    while robot.getTime() - start_time < 3.0:
        t = robot.getTime()
        motors[7].setPosition(0.3 * math.sin(3 * t))
        motors[9].setPosition(0.5 + 0.3 * math.sin(4 * t))
        step()
    stand_up(2.0)

# =========================================
# EMOTIONS
# =========================================
def emotion_happy():
    speak("I am feeling very happy!")
    print("[EMOTION] Happy!")
    target = [-0.3, 0.0, 0.5, 0.8, -1.4, -1.0, 0.5, -0.8, 1.4, 1.0] + STABLE_LEGS
    movement_decomposition(target, 1.0)
    start_time = robot.getTime()
    while robot.getTime() - start_time < 3.0:
        t = robot.getTime()
        motors[1].setPosition(0.3 * math.sin(4 * t))
        motors[0].setPosition(-0.2 + 0.1 * math.sin(3 * t))
        step()
    stand_up(1.5)

def emotion_sad():
    speak("I am feeling very sad.")
    print("[EMOTION] Sad!")
    target = [0.4, 0.0, 2.0, 0.1, -1.4, -0.3, 2.0, -0.1, 1.4, 0.3] + STABLE_LEGS
    movement_decomposition(target, 2.0)
    start_time = robot.getTime()
    while robot.getTime() - start_time < 4.0:
        t = robot.getTime()
        motors[1].setPosition(0.2 * math.sin(1.5 * t))
        step()
    stand_up(2.0)

def emotion_angry():
    speak("I am feeling very angry!")
    print("[EMOTION] Angry!")
    target = [0.1, 0.0, 1.2, 0.5, 0.0, -0.8, 1.2, -0.5, 0.0, 0.8] + STABLE_LEGS
    movement_decomposition(target, 1.0)
    start_time = robot.getTime()
    while robot.getTime() - start_time < 3.0:
        t = robot.getTime()
        motors[1].setPosition(0.4 * math.sin(6 * t))
        step()
    stand_up(1.5)

# =========================================
# MOTION FILES
# =========================================
def find_motion_file(filename):
    candidates = [filename, os.path.join("motions", filename),
                  os.path.join("..", "..", "motions", filename)]
    for path in candidates:
        if os.path.exists(path):
            return path
    print(f"[WARN] Not found: {filename}")
    return None

forward_path     = find_motion_file("Forwards50.motion")
turn_left_path   = find_motion_file("TurnLeft40.motion")
turn_right_path  = find_motion_file("TurnRight40.motion")
turn_left60_path = find_motion_file("TurnLeft60.motion")

if not all([forward_path, turn_left_path, turn_right_path]):
    print("[FATAL] Missing core motion files.")
    while True: step()

forwards_motion   = Motion(forward_path)
turnleft_motion   = Motion(turn_left_path)
turnright_motion  = Motion(turn_right_path)
turnleft60_motion = Motion(turn_left60_path) if turn_left60_path else None

def get_pos():
    v = gps.getValues()
    return v[0], v[1]

def dist2d(x1, y1, x2, y2):
    return math.sqrt((x2-x1)**2 + (y2-y1)**2)

def walk_forward():
    forwards_motion.stop()
    forwards_motion.play()
    while not forwards_motion.isOver():
        step()
    settle(15)

def turn_left():
    print("[TURN] Left 40")
    turnleft_motion.stop()
    turnleft_motion.play()
    while not turnleft_motion.isOver():
        step()
    settle(30)

def turn_right():
    print("[TURN] Right 40")
    turnright_motion.stop()
    turnright_motion.play()
    while not turnright_motion.isOver():
        step()
    settle(30)

def turn_left60():
    if turnleft60_motion:
        print("[TURN] Left 60")
        turnleft60_motion.stop()
        turnleft60_motion.play()
        while not turnleft60_motion.isOver():
            step()
        settle(30)
    else:
        print("[WARN] TurnLeft60 not found, using 2x TurnLeft40")
        turn_left()
        turn_left()

# =========================================
# NAVIGATION
# =========================================
def go_to_chair1():
    speak("I am going to chair one")
    print("[NAV] Going to Chair1 (0,3)...")
    turn_left60()
    settle(30)
    turn_left()
    settle(30)
    for i in range(100):
        x, y = get_pos()
        if dist2d(x, y, 0.0, 3.0) <= 0.8:
            print("[NAV] Reached Chair1!")
            break
        walk_forward()
        if i % 10 == 0:
            print(f"[NAV] step={i} pos=({x:.2f},{y:.2f})")
    wave_hand()
    speak("I have arrived at chair one")

def go_to_chair2():
    speak("I am going to chair two")
    print("[NAV] Going to Chair2 (3,0)...")
    for i in range(80):
        x, y = get_pos()
        if dist2d(x, y, 3.0, 0.0) <= 0.8:
            print("[NAV] Reached Chair2!")
            break
        walk_forward()
        if i % 10 == 0:
            print(f"[NAV] step={i} pos=({x:.2f},{y:.2f})")
    wave_hand()
    speak("I have arrived at chair two")

def go_to_ball1():
    speak("I am going to ball one")
    print("[NAV] Going to Ball1 (3,3)...")
    turn_left()
    settle(30)
    for i in range(120):
        x, y = get_pos()
        if dist2d(x, y, 3.0, 3.0) <= 0.8:
            print("[NAV] Reached Ball1!")
            break
        walk_forward()
        if i % 10 == 0:
            print(f"[NAV] step={i} pos=({x:.2f},{y:.2f})")
    wave_hand()
    speak("I have arrived at ball one")

def go_to_ball2():
    speak("I am going to ball two")
    print("[NAV] Going to Ball2 (2.4,-1.5)...")
    turn_right()
    settle(30)
    turn_right()
    settle(30)
    for i in range(100):
        x, y = get_pos()
        if dist2d(x, y, 2.4, -1.5) <= 0.8:
            print("[NAV] Reached Ball2!")
            break
        walk_forward()
        if i % 10 == 0:
            print(f"[NAV] step={i} pos=({x:.2f},{y:.2f})")
    wave_hand()
    speak("I have arrived at ball two")

# =========================================
# PATROL
# =========================================
patrolling = False

def patrol():
    global patrolling
    patrolling = True
    speak("Starting patrol mode")
    print("[PATROL] Starting patrol between Chair1 and Chair2...")
    going_to_chair2 = True

    while patrolling:
        if going_to_chair2:
            speak("Going to chair two")
            print("[PATROL] Going to Chair2...")
            for i in range(80):
                if not patrolling: break
                x, y = get_pos()
                if dist2d(x, y, 3.0, 0.0) <= 0.8:
                    print("[PATROL] Reached Chair2!")
                    break
                walk_forward()
            if patrolling:
                speak("Reached chair two")
                wave_hand()
                settle(30)
                turn_right()
                turn_right()
                turn_right()
                turn_right()
                settle(30)
                going_to_chair2 = False
        else:
            speak("Returning to start")
            print("[PATROL] Going back to start...")
            for i in range(80):
                if not patrolling: break
                x, y = get_pos()
                if dist2d(x, y, 0.0, 0.0) <= 0.8:
                    print("[PATROL] Reached start!")
                    break
                walk_forward()
            if patrolling:
                speak("Reached starting position")
                wave_hand()
                settle(30)
                turn_left60()
                turn_left()
                settle(30)
                going_to_chair2 = True

    speak("Patrol mode stopped")
    print("[PATROL] Stopped.")

# =========================================
# WEBSOCKET
# =========================================
WEBSOCKET_URL = "ws://localhost:8765"
pending_command = None
command_lock = threading.Lock()

def set_command(cmd):
    global pending_command
    with command_lock:
        pending_command = cmd
        print(f"[WS] Command queued: {cmd}")

def get_command():
    global pending_command
    with command_lock:
        cmd = pending_command
        pending_command = None
        return cmd

async def ws_client():
    while True:
        try:
            print(f"[WS] Connecting to {WEBSOCKET_URL}...")
            async with websockets.connect(WEBSOCKET_URL) as websocket:
                print("[WS] Connected!")
                async for message in websocket:
                    data = json.loads(message)
                    set_command(data.get("command", ""))
        except Exception as e:
            print(f"[WS] Failed: {e}. Retrying in 5s...")
            await asyncio.sleep(5)

def start_ws_thread():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(ws_client())

ws_thread = threading.Thread(target=start_ws_thread, daemon=True)
ws_thread.start()

# =========================================
# MAIN
# =========================================
print("[NAO] Standing up...")
stand_up(4.0)
settle(50)

x, y = get_pos()
print(f"[START] Robot at ({x:.3f},{y:.3f})")
speak("Hello! I am NAO robot. I am ready for your commands.")
print("[NAO] Ready! Listening for voice commands...")
print("[NAO] Say: 'go to chair one', 'go to chair two',")
print("[NAO]       'go to ball one', 'go to ball two',")
print("[NAO]       'be happy', 'be sad', 'be angry',")
print("[NAO]       'patrol', 'stop patrol', 'wave'")

while True:
    cmd = get_command()

    if cmd == "GO_TO_CHAIR1":
        patrolling = False
        go_to_chair1()
    elif cmd == "GO_TO_CHAIR2":
        patrolling = False
        go_to_chair2()
    elif cmd == "GO_TO_BALL1":
        patrolling = False
        go_to_ball1()
    elif cmd == "GO_TO_BALL2":
        patrolling = False
        go_to_ball2()
    elif cmd == "HAPPY":
        emotion_happy()
    elif cmd == "SAD":
        emotion_sad()
    elif cmd == "ANGRY":
        emotion_angry()
    elif cmd == "PATROL":
        patrol_thread = threading.Thread(target=patrol, daemon=True)
        patrol_thread.start()
    elif cmd == "STOP_PATROL":
        patrolling = False
        speak("Stopping patrol")
        print("[NAO] Patrol stopped.")
    elif cmd == "WAVE":
        wave_hand()
    elif cmd == "STOP":
        patrolling = False
        speak("Stopping now")
        print("[NAO] Stopped.")

    step()
