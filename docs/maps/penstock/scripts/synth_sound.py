"""PENSTOCK's sound, synthesised from nothing (no samples): ambience beds, one-shots, a sound map and a rotation 'journey'.

    python3 synth_sound.py OUT_DIR [ROUTE_S]

Every bed loops seamlessly: noise is made periodic by synthesising it in the frequency domain, and every tone is a whole multiple of
1/loop length. Mono, 44.1 kHz. Writes WAV masters and the sound map (JSON). Encode for the web with ffmpeg.
Z4's sound design for PENSTOCK (owner: "The sound I'll let you play with and do whatever you want").
"""
import json
import math
import os
import sys
import wave

import numpy as np

SR = 44100
out = sys.argv[1]
ROUTE_S = float(sys.argv[2]) if len(sys.argv) > 2 else 6.18
os.makedirs(out, exist_ok=True)
rng = np.random.default_rng(1201)


def save(name, x, peak=0.89):
    x = np.asarray(x, dtype=np.float64)
    x = x / (np.max(np.abs(x)) + 1e-12) * peak
    pcm = (x * 32767).astype(np.int16)
    with wave.open(os.path.join(out, name + ".wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("WAV", name, f"{len(x) / SR:.2f} s")


def periodic_noise(seconds, shape):
    """Noise whose spectrum is |shape(f)|, periodic over `seconds` (so it loops without a seam)."""
    n = int(seconds * SR)
    f = np.fft.rfftfreq(n, 1 / SR)
    spec = (rng.normal(size=f.size) + 1j * rng.normal(size=f.size)) * shape(np.maximum(f, 1e-3))
    spec[0] = 0
    return np.fft.irfft(spec, n)


def band(lo, hi, slope=4.0):
    return lambda f: 1 / (1 + (lo / f) ** slope) / (1 + (f / hi) ** slope)


def filt(x, shape):
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(spec * shape(np.maximum(f, 1e-3)), len(x))


def smooth_periodic(seconds, harmonics, lo=1, hi=6):
    """A slow random envelope made of whole-period sinusoids (loops)."""
    t = np.arange(int(seconds * SR)) / SR
    e = np.zeros_like(t)
    for k in range(lo, hi + 1):
        e += rng.uniform(0.3, 1.0) / k * np.sin(2 * math.pi * k / seconds * t + rng.uniform(0, 6.283))
    return e


def reverb_ir(seconds, decay, bright=4000):
    n = int(seconds * SR)
    t = np.arange(n) / SR
    ir = rng.normal(size=n) * np.exp(-t * 6.9 / decay)
    ir = filt(ir, lambda f: 1 / (1 + (f / bright) ** 2))
    ir[0] = 1.0
    return ir / np.sqrt(np.sum(ir ** 2))


def convolve(x, ir, circular=False):
    if circular:
        n = len(x)
        irp = np.zeros(n)
        irp[:min(n, len(ir))] = ir[:n]
        return np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(irp), n)
    n = len(x) + len(ir) - 1
    m = 1 << (n - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(ir, m), m)[:n]


LOOP = 16.0
t = np.arange(int(LOOP * SR)) / SR

# 1. Hall hum: two generators a hair apart (50 and 50.125 Hz beat every 8 s), mains-like harmonics, a low room bed.
hum = np.zeros_like(t)
for base, gain in ((50.0, 1.0), (50.125, 0.8)):
    for h, a in ((1, 1.0), (2, 0.55), (3, 0.32), (4, 0.18), (6, 0.08), (8, 0.04)):
        hum += gain * a * np.sin(2 * math.pi * base * h * t + rng.uniform(0, 6.283))
hum *= 1 + 0.08 * np.sin(2 * math.pi * t / 4.0)
hum += 0.35 * periodic_noise(LOOP, band(30, 260))
save("hall_hum", hum, 0.6)

# 2. Crown wind: gusting band noise with a faint whistle; open sky and nothing else.
gust = 0.55 + 0.45 * np.tanh(1.6 * smooth_periodic(LOOP, 6, 1, 7))
wind = periodic_noise(LOOP, band(180, 1400, 2.5)) * gust
whistle = periodic_noise(LOOP, lambda f: np.exp(-((f - 760) / 35) ** 2)) * (gust ** 3)
save("crown_wind", wind + 0.6 * whistle, 0.75)

# 3. Plunge roar: falling water, broad and churning; loops over 8 s.
L8 = 8.0
t8 = np.arange(int(L8 * SR)) / SR
roar = periodic_noise(L8, lambda f: band(120, 6500, 2.0)(f) / np.sqrt(f / 300 + 1))
churn = 1 + 0.18 * np.sin(2 * math.pi * 5.0 * t8) + 0.12 * np.sin(2 * math.pi * 7.25 * t8 + 1.3)
save("plunge_roar", roar * churn, 0.8)

# 4. Splash: the map's tell. Body thump, spray burst, bubbling tail, in the Valve Pit's hard reverb.
d = int(2.6 * SR)
ts = np.arange(d) / SR
thump = np.sin(2 * math.pi * (38 + 40 * np.exp(-ts / 0.05)) * ts) * np.exp(-ts / 0.16)
spray = filt(rng.normal(size=d), band(500, 9000, 2.0)) * np.exp(-ts / 0.22) * (1 - np.exp(-ts / 0.004))
bubbles = np.zeros(d)
for _ in range(60):
    t0 = rng.uniform(0.08, 1.3)
    i0 = int(t0 * SR)
    ln = int(rng.uniform(0.02, 0.06) * SR)
    fr = rng.uniform(420, 1700)
    tt = np.arange(ln) / SR
    blip = np.sin(2 * math.pi * fr * (1 + 1.5 * tt / tt[-1]) * tt) * np.exp(-tt / 0.012)
    bubbles[i0:i0 + ln] += blip[:max(0, min(ln, d - i0))] * np.exp(-t0 / 0.5) * 0.5
dry = 1.0 * thump + 0.9 * spray + bubbles
splash = convolve(dry, reverb_ir(1.6, 1.3, 5000))[:d] * 0.55 + dry * 0.8
save("splash", splash, 0.95)

# 5. Well: dark room tone and drips in a cavern. Circular reverb, so it loops.
room = 0.25 * periodic_noise(LOOP, band(25, 180))
drips = np.zeros_like(t)
for k in range(11):
    i0 = int((k + rng.uniform(0.1, 0.9)) / 11 * LOOP * SR)
    ln = int(0.035 * SR)
    tt = np.arange(ln) / SR
    fr = rng.uniform(1100, 1900)
    drips[i0:i0 + ln] += np.sin(2 * math.pi * fr * (1 + 1.2 * tt / tt[-1]) * tt) * np.exp(-tt / 0.008) * rng.uniform(0.4, 1.0)
well = room + convolve(drips, reverb_ir(3.0, 2.6, 3000), circular=True) * 1.4 + 0.15 * drips
well += 0.06 * (hum if len(hum) == len(well) else 0)        # the hall's hum, heard through the ceiling
save("well_room", well, 0.6)

# 6. Metal step: a boot on steel grating (Gantry, Jib, Catwalk, Valve Walk, Bridge).
d = int(0.55 * SR)
ts = np.arange(d) / SR
step = filt(rng.normal(size=d), band(800, 8000)) * np.exp(-ts / 0.006) * 0.8
for fr, dec, a in ((523, 0.22, 0.5), (1187, 0.16, 0.45), (1873, 0.12, 0.35), (2910, 0.08, 0.25), (141, 0.05, 0.7)):
    step += a * np.sin(2 * math.pi * fr * ts + rng.uniform(0, 6.283)) * np.exp(-ts / dec)
save("metal_step", step, 0.8)

# 7. The rotation, heard: the Plunge route timed to the measured lower bound (default 6.18 s).
#    Crown wind -> footsteps to the mouth -> vault -> 24 m fall (roar rising, wind gone) -> splash -> the Well's room.
total = 4.0 + ROUTE_S + 6.0
n = int(total * SR)
tj = np.arange(n) / SR
fall_t = math.sqrt(2 * 24 / 13.0)            # 24 m at 13 m/s^2: the map's gravity
t_vault = 4.0 + ROUTE_S - 1.4 - fall_t       # walk ends, vault, fall; the last 1.4 s walk out of the pool to the plant
t_land = t_vault + 0.25 + fall_t


def tile(x, n):
    return np.tile(x, n // len(x) + 1)[:n]


env = lambda a, b, t, rise=0.4: np.clip((t - a) / rise, 0, 1) * np.clip((b - t) / rise, 0, 1)
mix = 0.55 * tile(wind / np.max(np.abs(wind)), n) * np.clip((t_vault + 0.4 - tj) / 0.5, 0, 1)
r = tile(roar / np.max(np.abs(roar)), n)
mix += r * np.clip((tj - (t_vault - 1.5)) / (t_vault + fall_t - (t_vault - 1.5)), 0, 1) ** 2 * (tj < t_land) * 0.9
mix += r * 0.18 * (tj >= t_land) * np.exp(-(tj - t_land) / 2.5)
for k in range(int((t_vault - 4.0) / 0.32)):
    i0 = int((4.0 + k * 0.32) * SR)
    mix[i0:i0 + len(step)] += 0.45 * step[:max(0, min(len(step), n - i0))] / np.max(np.abs(step))
i0 = int(t_land * SR)
sp = splash / np.max(np.abs(splash))
mix[i0:i0 + len(sp)] += 1.1 * sp[:max(0, min(len(sp), n - i0))]
wl = tile(well / np.max(np.abs(well)), n)
mix += 0.5 * wl * np.clip((tj - t_land - 0.3) / 1.5, 0, 1)
fade = np.clip(tj / 1.0, 0, 1) * np.clip((total - tj) / 1.5, 0, 1)
save("plunge_journey", mix * fade, 0.9)

soundmap = {
    "about": "PENSTOCK sound map (Z4 design). Positions in map metres (x, y, z). Emitters are design intent for an O3DE audio pass.",
    "beds": [
        {"sound": "hall_hum", "where": "Turbine Hall", "sources": [[-13, 1, 3], [0, 1, 3], [13, 1, 3]], "radius": 30, "note": "thins as you climb: -6 dB at +12"},
        {"sound": "crown_wind", "where": "Crown and Spiral top", "source": [46, -20, 17], "radius": 15, "min_z": 13, "note": "the only sound on the Crown"},
        {"sound": "plunge_roar", "where": "Plunge shaft", "line": [[55.35, -20, -8], [55.35, -20, 16]], "radius": 9},
        {"sound": "well_room", "where": "Well, Valve Pit, Tailrace (last 20 m)", "volume": [34, 62, -34, -9.5, -8, -1.4], "note": "cavern reverb; drips"},
    ],
    "events": [
        {"sound": "splash", "trigger": "a player lands in the Valve Pit pool from a fall of more than 4 m",
         "audible": "throughout the Well, the Valve Pit and the Tailrace's last 20 m (a rule, not attenuation)", "rule": "PENSTOCK_Decisions.md"},
        {"sound": "metal_step", "trigger": "footsteps on metal surfaces",
         "surfaces": ["Hall.Gantry", "Jib", "Catwalk", "ValveWalk", "PenstockBridge", "Hall.Gallery*"],
         "note": "a running player on the Jib is audible from the Crown"},
    ],
    "journey": {"sound": "plunge_journey", "route_model_s": ROUTE_S, "fall_s": round(fall_t, 2),
                "timeline": {"walk": [4.0, round(t_vault, 2)], "vault": round(t_vault, 2), "land": round(t_land, 2)}},
}
json.dump(soundmap, open(os.path.join(out, "soundmap.json"), "w"), indent=1)
print("SOUNDMAP written; journey vault", round(t_vault, 2), "land", round(t_land, 2))
