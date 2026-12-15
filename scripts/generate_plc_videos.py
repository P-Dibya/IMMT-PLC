import os
import math
import json
import wave
import subprocess
import numpy as np
import pyttsx3
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = r"d:\Dibya Jyoti Practice\heart of life\static\videos"
IMG_DIR = r"d:\Dibya Jyoti Practice\heart of life\static\images"
DATA_DIR = r"d:\Dibya Jyoti Practice\heart of life\data"
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(IMG_DIR, exist_ok=True)

W, H = 1280, 720
FPS = 20

# Colors (Cyber Automation Dark Industrial Palette)
BG = (10, 12, 20)
PANEL = (17, 24, 39)
BORDER = (0, 180, 225)
CYAN = (0, 212, 255)
GREEN = (0, 255, 136)
AMBER = (255, 170, 0)
RED = (255, 77, 109)
WHITE = (234, 240, 248)
MUTED = (139, 148, 158)
DIM_LINE = (35, 52, 74)


def load_font(size, mono=False):
    candidates = [
        r"C:\Windows\Fonts\consolab.ttf" if mono else r"C:\Windows\Fonts\seguisb.ttf",
        r"C:\Windows\Fonts\consola.ttf" if mono else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arial.ttf",
    ]
    for c in candidates:
        if os.path.exists(c):
            return ImageFont.truetype(c, size)
    return ImageFont.load_default()


F_TITLE = load_font(34)
F_SUB = load_font(20)
F_BODY = load_font(19)
F_MONO = load_font(18, mono=True)
F_SMALL = load_font(15, mono=True)


def synthesize_narration(text: str, wav_path: str) -> float:
    engine = pyttsx3.init()
    engine.setProperty("rate", 155)
    voices = engine.getProperty("voices")
    if voices:
        engine.setProperty("voice", voices[0].id)
    engine.save_to_file(text, wav_path)
    engine.runAndWait()
    with wave.open(wav_path, "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return max(12.0, frames / float(rate))


def draw_chrome(draw, title, subtitle, progress, caption, tag_badge):
    # Subtle grid
    for x in range(0, W, 64):
        draw.line([(x, 0), (x, H)], fill=(18, 25, 40), width=1)
    for y in range(0, H, 64):
        draw.line([(0, y), (W, y)], fill=(18, 25, 40), width=1)

    # Top header bar
    draw.rectangle([(0, 0), (W, 86)], fill=(13, 17, 28))
    draw.line([(0, 86), (W, 86)], fill=CYAN, width=2)
    draw.rounded_rectangle([(32, 20), (220, 64)], radius=8, fill=(0, 48, 68), outline=CYAN, width=2)
    draw.text((48, 30), tag_badge, font=F_MONO, fill=CYAN)
    draw.text((242, 16), title, font=F_TITLE, fill=WHITE)
    draw.text((242, 54), subtitle, font=F_SMALL, fill=MUTED)

    # Bottom caption + progress bar
    draw.rectangle([(0, H - 92), (W, H)], fill=(11, 15, 24))
    draw.line([(0, H - 92), (W, H - 92)], fill=DIM_LINE, width=1)
    draw.text((40, H - 72), caption, font=F_BODY, fill=WHITE)
    # Progress track
    draw.rounded_rectangle([(40, H - 28), (W - 40, H - 16)], radius=6, fill=(28, 38, 56))
    pw = int((W - 80) * max(0.02, min(1.0, progress)))
    draw.rounded_rectangle([(40, H - 28), (40 + pw, H - 16)], radius=6, fill=GREEN)


def render_video_1_frame(t, dur):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    p = t / dur
    phase = int((t / dur) * 4) % 4  # 0: Input Scan, 1: Logic Eval, 2: Latch Active, 3: Output Update

    captions = [
        "1. INPUT SCAN: PLC reads 24V DC field state on I0.0 (Start) and I0.1 (Stop NC).",
        "2. PROGRAM SCAN: CPU evaluates Ladder Network 1 — Start pulse energizes Seal-In latch.",
        "3. LATCHING: Q0.0 contact closes in parallel so motor/buzzer stays energized after release.",
        "4. OUTPUT UPDATE: Physical output module drives Q0.0 (+24V DC) to field actuator.",
    ]
    draw_chrome(
        d,
        "PLC Scan Cycle & Ladder Logic Foundations",
        "CSIR-IMMT Day 1 · Siemens S7-1500 / Exp 01 & Exp 05 Seal-In Circuit",
        p,
        captions[phase],
        "AI LAB · VOL 01",
    )

    # Left panel: 3-stage PLC scan cycle ring
    d.rounded_rectangle([(40, 110), (470, 596)], radius=16, fill=PANEL, outline=DIM_LINE, width=2)
    d.text((64, 128), "CYCLIC EXECUTION ENGINE", font=F_MONO, fill=CYAN)
    stages = [
        ("1. Read Physical Inputs", "DI I0.0 .. I0.7 -> PII", 0),
        ("2. Execute OB1 Ladder", "Evaluate NO / NC / Coils", 1),
        ("3. Diagnostics & Comms", "PROFINET / OPC UA", 2),
        ("4. Write Process Outputs", "PIQ -> DO Q0.0 .. Q0.7", 3),
    ]
    for idx, (st_title, st_sub, st_i) in enumerate(stages):
        y0 = 178 + idx * 100
        active = phase == st_i
        col = GREEN if active else DIM_LINE
        bgc = (0, 52, 38) if active else (22, 30, 46)
        d.rounded_rectangle([(64, y0), (446, y0 + 78)], radius=12, fill=bgc, outline=col, width=2)
        d.ellipse([(80, y0 + 25), (104, y0 + 49)], fill=GREEN if active else (60, 75, 95))
        d.text((120, y0 + 14), st_title, font=F_BODY, fill=WHITE if active else MUTED)
        d.text((120, y0 + 44), st_sub, font=F_SMALL, fill=CYAN if active else MUTED)

    # Right panel: Animated Ladder Logic Network
    d.rounded_rectangle([(500, 110), (1240, 596)], radius=16, fill=PANEL, outline=DIM_LINE, width=2)
    d.text((528, 128), "OB1 · NETWORK 1: START / STOP SEAL-IN LATCH", font=F_MONO, fill=CYAN)

    # Power rails
    d.line([(540, 190), (540, 520)], fill=GREEN, width=5)
    d.line([(1190, 190), (1190, 520)], fill=CYAN, width=5)

    start_on = phase in (0, 1)
    latched = phase in (1, 2, 3)
    stop_ok = True
    out_on = latched and stop_ok

    # Top rung: I0.0 (Start) -- I0.1 (Stop NC) -- ( Q0.0 )
    y_top = 260
    c_left = GREEN
    c_mid = GREEN if (start_on or latched) else MUTED
    c_out = GREEN if out_on else MUTED

    # Wire left -> I0.0
    d.line([(540, y_top), (640, y_top)], fill=c_left, width=4)
    # I0.0 NO contact
    d.line([(640, y_top - 22), (640, y_top + 22)], fill=GREEN if start_on else WHITE, width=4)
    d.line([(668, y_top - 22), (668, y_top + 22)], fill=GREEN if start_on else WHITE, width=4)
    d.text((624, y_top - 52), "I0.0 Start", font=F_SMALL, fill=GREEN if start_on else WHITE)

    # Wire -> I0.1 NC
    d.line([(668, y_top), (860, y_top)], fill=c_mid, width=4)
    d.line([(860, y_top - 22), (860, y_top + 22)], fill=GREEN if stop_ok else RED, width=4)
    d.line([(888, y_top - 22), (888, y_top + 22)], fill=GREEN if stop_ok else RED, width=4)
    d.line([(856, y_top + 20), (892, y_top - 20)], fill=AMBER, width=3)  # NC slash
    d.text((840, y_top - 52), "I0.1 Stop(NC)", font=F_SMALL, fill=WHITE)

    # Wire -> Q0.0 coil
    d.line([(888, y_top), (1070, y_top)], fill=c_out, width=4)
    d.arc([(1070, y_top - 24), (1094, y_top + 24)], start=110, end=250, fill=c_out, width=4)
    d.arc([(1092, y_top - 24), (1116, y_top + 24)], start=290, end=70, fill=c_out, width=4)
    if out_on:
        d.ellipse([(1083, y_top - 10), (1103, y_top + 10)], fill=GREEN)
    d.line([(1116, y_top), (1190, y_top)], fill=c_out, width=4)
    d.text((1062, y_top - 52), "Q0.0 Coil", font=F_SMALL, fill=GREEN if out_on else WHITE)

    # Parallel branch: Q0.0 latch
    y_bot = 380
    d.line([(590, y_top), (590, y_bot)], fill=GREEN, width=4)
    d.line([(590, y_bot), (640, y_bot)], fill=GREEN, width=4)
    d.line([(640, y_bot - 22), (640, y_bot + 22)], fill=GREEN if latched else WHITE, width=4)
    d.line([(668, y_bot - 22), (668, y_bot + 22)], fill=GREEN if latched else WHITE, width=4)
    d.text((624, y_bot + 30), "Q0.0 Latch", font=F_SMALL, fill=GREEN if latched else MUTED)
    d.line([(668, y_bot), (760, y_bot)], fill=GREEN if latched else MUTED, width=4)
    d.line([(760, y_bot), (760, y_top)], fill=GREEN if latched else MUTED, width=4)

    # Status LEDs strip
    d.rounded_rectangle([(540, 470), (1190, 560)], radius=12, fill=(11, 17, 28), outline=DIM_LINE, width=2)
    leds = [("I0.0 START", start_on), ("I0.1 STOP_NC", stop_ok), ("M0.0 LATCH", latched), ("Q0.0 OUTPUT", out_on)]
    for i, (lbl, on) in enumerate(leds):
        lx = 565 + i * 155
        d.ellipse([(lx, 496), (lx + 24, 520)], fill=GREEN if on else (45, 55, 70))
        d.text((lx + 32, 498), lbl, font=F_SMALL, fill=WHITE if on else MUTED)
    return np.array(img)


def render_video_2_frame(t, dur):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    p = t / dur
    # Phases: 0 Idle, 1 Star K1+K2, 2 Dead-time Interlock, 3 Delta K1+K3
    if p < 0.2:
        ph = 0
    elif p < 0.55:
        ph = 1
    elif p < 0.68:
        ph = 2
    else:
        ph = 3

    captions = [
        "STANDBY: 3-phase motor at rest. All contactors K1 (Main), K2 (Star), K3 (Delta) open.",
        "STAR START (K1 + K2): Motor starts at 58% phase voltage, cutting inrush current by 3x.",
        "INTERLOCK GAP (50ms): Timer T1 opens K2 Star BEFORE K3 Delta closes — prevents phase fault!",
        "DELTA RUN (K1 + K3): Motor transitions to full 400V line voltage at rated torque.",
    ]
    draw_chrome(
        d,
        "Star-Delta Starter & Sequential Motor Control",
        "CSIR-IMMT Exp 05, 06 & 07 · K1 Main / K2 Star / K3 Delta Interlocking",
        p,
        captions[ph],
        "AI LAB · VOL 02",
    )

    k1 = ph in (1, 2, 3)
    k2 = ph == 1
    k3 = ph == 3

    # Contactors panel
    d.rounded_rectangle([(40, 110), (620, 596)], radius=16, fill=PANEL, outline=DIM_LINE, width=2)
    d.text((64, 128), "CONTACTOR & INTERLOCK STATUS", font=F_MONO, fill=CYAN)

    cards = [
        ("K1 · MAIN CONTACTOR (Q0.0)", "Line Supply L1-L2-L3", k1, CYAN),
        ("K2 · STAR CONTACTOR (Q0.1)", "Neutral Short · Soft Start", k2, AMBER),
        ("K3 · DELTA CONTACTOR (Q0.2)", "Full 400V Rated Run", k3, GREEN),
    ]
    for i, (name, desc, on, col) in enumerate(cards):
        y0 = 180 + i * 116
        d.rounded_rectangle([(64, y0), (596, y0 + 94)], radius=12, fill=(16, 42, 46) if on else (20, 26, 40), outline=col if on else DIM_LINE, width=3 if on else 1)
        d.ellipse([(86, y0 + 30), (118, y0 + 62)], fill=col if on else (50, 60, 75))
        d.text((138, y0 + 18), name, font=F_BODY, fill=WHITE if on else MUTED)
        d.text((138, y0 + 50), desc, font=F_SMALL, fill=col if on else MUTED)
        d.text((490, y0 + 32), "CLOSED" if on else "OPEN", font=F_MONO, fill=col if on else MUTED)

    if ph == 2:
        d.rounded_rectangle([(64, 530), (596, 576)], radius=10, fill=(65, 35, 10), outline=AMBER, width=2)
        d.text((90, 542), "INTERLOCK SAFETY GAP: K2 & K3 MUTUALLY EXCLUSIVE", font=F_SMALL, fill=AMBER)

    # Right panel: Inrush Current Curve
    d.rounded_rectangle([(650, 110), (1240, 596)], radius=16, fill=PANEL, outline=DIM_LINE, width=2)
    d.text((676, 128), "MOTOR CURRENT PROFILE (I_start vs I_rated)", font=F_MONO, fill=CYAN)

    gx0, gy0, gw, gh = 700, 190, 490, 340
    d.line([(gx0, gy0), (gx0, gy0 + gh)], fill=MUTED, width=2)
    d.line([(gx0, gy0 + gh), (gx0 + gw, gy0 + gh)], fill=MUTED, width=2)

    # Draw DOL reference dashed curve (high peak)
    pts_dol = []
    pts_sd = []
    max_x = int(gw * min(1.0, p * 1.05))
    for dx in range(0, max_x, 4):
        u = dx / float(gw)
        dol = 0.85 * math.exp(-3.2 * u) + 0.22
        if u < 0.2:
            sd = 0.02
        elif u < 0.55:
            sd = 0.32 * math.exp(-2.8 * (u - 0.2)) + 0.14
        elif u < 0.65:
            sd = 0.05
        else:
            sd = 0.40 * math.exp(-4.0 * (u - 0.65)) + 0.22
        pts_dol.append((gx0 + dx, gy0 + gh - int(dol * gh)))
        pts_sd.append((gx0 + dx, gy0 + gh - int(sd * gh)))

    if len(pts_dol) > 1:
        d.line(pts_dol, fill=RED, width=2)
        d.line(pts_sd, fill=GREEN, width=4)
    d.text((gx0 + 18, gy0 + 16), "Red: Direct-On-Line Inrush (600% FLA)", font=F_SMALL, fill=RED)
    d.text((gx0 + 18, gy0 + 40), "Green: Star-Delta Reduced Inrush (200% FLA)", font=F_SMALL, fill=GREEN)
    return np.array(img)


def render_video_3_frame(t, dur):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    p = t / dur
    ph = int(p * 4) % 4
    captions = [
        "FIELD LAYER (L1): S7-1500 PLC reads AI_0_Value (4-20 mA) and discrete valve feedback.",
        "OPC UA SERVER (ns=3): PLC exposes encrypted NodeSet tags over TCP port 4840.",
        "SCADA MTU (L2): Supervisory client polls tag dictionary & updates ISA-101 mimic graphics.",
        "OPERATOR COMMAND: SCADA sends b_CV1_Open_Man=TRUE back to PLC with audit logging.",
    ]
    draw_chrome(
        d,
        "SCADA Architecture, OPC UA & ISA-101 HMI",
        "CSIR-IMMT Day 3 & 4 · Real S7-1500 OPC UA NodeSet (449 Tags)",
        p,
        captions[ph],
        "AI LAB · VOL 03",
    )

    # 3 architectural boxes connected by animated packet dots
    boxes = [
        (60, 160, 380, 520, "S7-1500 PLC", ["OPC UA Server", "ns=3;s=\"AI_0_Value\"", "ns=3;s=\"AQ_0_Value\"", "b_CV1_Open_Man"], CYAN),
        (460, 160, 820, 520, "OPC UA / MODBUS", ["SecurityPolicy: Basic256Sha256", "X.509 Mutual Auth", "Publish Interval: 250ms", "Deterministic Telemetry"], AMBER),
        (900, 160, 1220, 520, "SCADA ISA-101 HMI", ["Tank Level Mimic", "Alarm Banner (ISA-18.2)", "Historian DB Sync", "Operator Setpoint Write"], GREEN),
    ]
    for x0, y0, x1, y1, title, lines, col in boxes:
        d.rounded_rectangle([(x0, y0), (x1, y1)], radius=16, fill=PANEL, outline=col, width=2)
        d.text((x0 + 24, y0 + 22), title, font=F_MONO, fill=col)
        d.line([(x0 + 20, y0 + 58), (x1 - 20, y0 + 58)], fill=DIM_LINE, width=2)
        for idx, line in enumerate(lines):
            d.text((x0 + 24, y0 + 82 + idx * 46), line, font=F_SMALL, fill=WHITE)

    # Animated tank fill inside SCADA box
    lvl = 0.25 + 0.55 * (0.5 + 0.5 * math.sin(t * 1.4))
    tx0, ty0, tx1, ty1 = 950, 370, 1170, 495
    d.rounded_rectangle([(tx0, ty0), (tx1, ty1)], radius=8, fill=(15, 22, 34), outline=CYAN, width=2)
    fill_h = int((ty1 - ty0 - 8) * lvl)
    d.rounded_rectangle([(tx0 + 4, ty1 - 4 - fill_h), (tx1 - 4, ty1 - 4)], radius=4, fill=(0, 165, 220))
    d.text((tx0 + 52, ty0 + 48), f"LEVEL: {int(lvl*100)}%", font=F_MONO, fill=WHITE)

    # Animated packets between boxes
    for conn_x0, conn_x1 in [(380, 460), (820, 900)]:
        d.line([(conn_x0, 340), (conn_x1, 340)], fill=CYAN, width=4)
        dot_x = conn_x0 + int(((t * 1.8) % 1.0) * (conn_x1 - conn_x0))
        d.ellipse([(dot_x - 8, 332), (dot_x + 8, 348)], fill=GREEN)

    return np.array(img)


def render_video_4_frame(t, dur):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    p = t / dur
    ph = int(p * 4) % 4
    captions = [
        "CLOSED-LOOP PID: Controller compares Setpoint (SP) and Process Variable (PV) continuously.",
        "TUNING GAINS: Kp reduces rise time, Ki eliminates steady-state error, Kd damps overshoot.",
        "ISA-18.2 ALARMS: LL, L, H, HH bands with deadbands prevent operator alarm flooding.",
        "IEC 62443 SECURITY: OT DMZ firewall isolates PLC control zone from untrusted IT networks.",
    ]
    draw_chrome(
        d,
        "PID Process Control, Alarms & OT Cybersecurity",
        "CSIR-IMMT Day 5 & Exp 16–19 · Closed-Loop Tuning & IEC 62443 Defense",
        p,
        captions[ph],
        "AI LAB · VOL 04",
    )

    # Left: PID step response curve + ISA-18.2 alarm bands
    d.rounded_rectangle([(40, 110), (740, 596)], radius=16, fill=PANEL, outline=DIM_LINE, width=2)
    d.text((64, 128), "PID STEP RESPONSE & ISA-18.2 ALARM BANDS", font=F_MONO, fill=CYAN)
    gx0, gy0, gw, gh = 80, 190, 620, 350
    # Alarm threshold lines
    hh_y = gy0 + int(gh * 0.14)
    sp_y = gy0 + int(gh * 0.38)
    ll_y = gy0 + int(gh * 0.84)
    d.line([(gx0, hh_y), (gx0 + gw, hh_y)], fill=RED, width=2)
    d.text((gx0 + gw - 120, hh_y - 20), "HH ALARM 90%", font=F_SMALL, fill=RED)
    d.line([(gx0, sp_y), (gx0 + gw, sp_y)], fill=AMBER, width=2)
    d.text((gx0 + gw - 120, sp_y - 20), "SETPOINT 65%", font=F_SMALL, fill=AMBER)
    d.line([(gx0, ll_y), (gx0 + gw, ll_y)], fill=RED, width=2)
    d.text((gx0 + gw - 120, ll_y - 20), "LL ALARM 15%", font=F_SMALL, fill=RED)

    d.line([(gx0, gy0), (gx0, gy0 + gh)], fill=MUTED, width=2)
    d.line([(gx0, gy0 + gh), (gx0 + gw, gy0 + gh)], fill=MUTED, width=2)

    pts = []
    max_x = int(gw * min(1.0, p * 1.1))
    for dx in range(0, max_x, 4):
        u = dx / float(gw) * 6.0
        pv_norm = 0.62 * (1.0 - math.exp(-1.15 * u) * (math.cos(2.4 * u) + 0.45 * math.sin(2.4 * u)))
        py = gy0 + gh - int(max(0.02, min(0.95, pv_norm)) * gh)
        pts.append((gx0 + dx, py))
    if len(pts) > 1:
        d.line(pts, fill=GREEN, width=4)

    # Right: IEC 62443 Zones & Conduits security shield
    d.rounded_rectangle([(770, 110), (1240, 596)], radius=16, fill=PANEL, outline=DIM_LINE, width=2)
    d.text((796, 128), "IEC 62443 ZONES & CONDUITS", font=F_MONO, fill=CYAN)
    zones = [
        ("L4/L3: Enterprise & IT", "Untrusted / Corporate LAN", RED, 185),
        ("DMZ: Industrial Firewall", "OPC UA Proxy · Deep Packet Inspection", AMBER, 315),
        ("L1/L0: OT Control Zone", "S7-1500 PLC · Valve & Sensor I/O", GREEN, 445),
    ]
    for zt, zs, col, zy in zones:
        d.rounded_rectangle([(805, zy), (1205, zy + 96)], radius=12, fill=(18, 26, 40), outline=col, width=2)
        d.text((825, zy + 18), zt, font=F_BODY, fill=col)
        d.text((825, zy + 52), zs, font=F_SMALL, fill=WHITE)

    return np.array(img)


VIDEOS = [
    {
        "id": "plc-scan-ladder",
        "filename": "plc_scan_and_ladder.mp4",
        "poster": "poster_plc_scan.png",
        "title": "PLC Scan Cycle, Hardware & Seal-In Ladder Logic",
        "module": "Day 1 · CSIR-IMMT Foundations",
        "narration": (
            "Welcome to CSIR IMMT Industrial Automation Training. "
            "Every PLC operates on a deterministic cyclic scan engine. "
            "First, the CPU reads 24 volt DC field sensors such as Start I0.0 and Stop I0.1 into the process image input table. "
            "Second, OB1 executes Ladder Logic rungs from left to right. "
            "When Start closes, output coil Q0.0 energizes and seals itself in parallel, keeping the circuit latched even after the push button is released. "
            "Finally, the CPU updates physical output modules to drive industrial actuators safely."
        ),
        "renderer": render_video_1_frame,
    },
    {
        "id": "star-delta-motor",
        "filename": "star_delta_motor_control.mp4",
        "poster": "poster_star_delta.png",
        "title": "3-Phase Star-Delta Starter & Sequential Interlocking",
        "module": "Day 2 · Exp 05, 06 & 07 Motor Control",
        "narration": (
            "Direct on line starting of large three-phase induction motors draws up to six hundred percent locked rotor current. "
            "In Experiment six, the Star Delta starter solves this in two stages. "
            "First, main contactor K1 and star contactor K2 close, reducing phase voltage and cutting starting current to one third. "
            "After the IEC TON timer expires, a critical fifty millisecond interlock gap ensures K2 opens completely before Delta contactor K3 closes, preventing a catastrophic phase short circuit. "
            "The motor then runs continuously in Delta at rated torque."
        ),
        "renderer": render_video_2_frame,
    },
    {
        "id": "scada-opcua-hmi",
        "filename": "scada_opcua_architecture.mp4",
        "poster": "poster_scada_opcua.png",
        "title": "SCADA Architecture, OPC UA Tags & ISA-101 HMI",
        "module": "Day 3 & 4 · S7-1500 OPC UA Integration",
        "narration": (
            "Modern SCADA systems bridge the plant floor to supervisory control rooms using OPC UA. "
            "Inside the Siemens S7 1500 PLC, process variables such as analog input AI zero value and manual control valve command b CV1 Open Man are published under namespace three. "
            "OPC UA secures telemetry with X509 certificates and encrypted sessions over TCP port 4840. "
            "The SCADA Master Terminal Unit subscribes to these tags and renders clean ISA 101 high performance tank mimics, alarms, and historical trends."
        ),
        "renderer": render_video_3_frame,
    },
    {
        "id": "pid-alarms-security",
        "filename": "pid_alarms_ot_security.mp4",
        "poster": "poster_pid_security.png",
        "title": "PID Closed-Loop Control, ISA-18.2 Alarms & OT Security",
        "module": "Day 5 · Capstone & IEC 62443 Defense",
        "narration": (
            "In continuous process plants such as our Reaction Vessel and Tank Level Trainer, a PID controller continuously minimizes the error between setpoint and process variable. "
            "Proportional gain drives speed, integral action removes steady state offset, and derivative gain damps overshoot. "
            "ISA 18.2 alarm tiers from Low Low to High High protect operators from alarm floods. "
            "Finally, IEC 62443 zones and conduits enforce a strict DMZ firewall so enterprise IT traffic never reaches safety critical PLC logic."
        ),
        "renderer": render_video_4_frame,
    },
]


def build_videos():
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    manifest = []
    for v in VIDEOS:
        wav_path = os.path.join(OUT_DIR, v["id"] + ".wav")
        mp4_path = os.path.join(OUT_DIR, v["filename"])
        poster_path = os.path.join(IMG_DIR, v["poster"])
        vtt_path = os.path.join(OUT_DIR, v["id"] + ".vtt")

        dur = synthesize_narration(v["narration"], wav_path)
        total_frames = int(math.ceil(dur * FPS))

        # Save poster at 45% progress
        poster_arr = v["renderer"](dur * 0.45, dur)
        Image.fromarray(poster_arr).save(poster_path)

        # Write WebVTT captions
        sentences = [s.strip() + "." for s in v["narration"].split(".") if s.strip()]
        seg_dur = dur / max(1, len(sentences))
        with open(vtt_path, "w", encoding="utf-8") as vf:
            vf.write("WEBVTT\n\n")
            for idx, sent in enumerate(sentences):
                t0 = idx * seg_dur
                t1 = (idx + 1) * seg_dur
                vf.write(f"{int(t0//60):02d}:{t0%60:06.3f} --> {int(t1//60):02d}:{t1%60:06.3f}\n{sent}\n\n")

        cmd = [
            ffmpeg_exe,
            "-y",
            "-f", "rawvideo",
            "-vcodec", "rawvideo",
            "-s", f"{W}x{H}",
            "-pix_fmt", "rgb24",
            "-r", str(FPS),
            "-i", "-",
            "-i", wav_path,
            "-c:v", "libx264",
            "-preset", "fast",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac",
            "-b:a", "128k",
            "-shortest",
            "-movflags", "+faststart",
            mp4_path,
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        for fi in range(total_frames):
            frame = v["renderer"](fi / float(FPS), dur)
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", errors="ignore")
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"ffmpeg failed for {v['id']}: {stderr[-400:]}")
        if os.path.exists(wav_path):
            os.remove(wav_path)

        size_mb = round(os.path.getsize(mp4_path) / (1024 * 1024), 2)
        print(f"Generated {v['filename']} ({dur:.1f}s, {size_mb} MB)")
        manifest.append({
            "id": v["id"],
            "title": v["title"],
            "module": v["module"],
            "duration_sec": round(dur, 1),
            "size_mb": size_mb,
            "video_url": f"/static/videos/{v['filename']}",
            "poster_url": f"/static/images/{v['poster']}",
            "vtt_url": f"/static/videos/{v['id']}.vtt",
            "transcript": v["narration"],
        })

    with open(os.path.join(DATA_DIR, "videos_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print("All 4 AI PLC videos generated successfully!")


if __name__ == "__main__":
    build_videos()
