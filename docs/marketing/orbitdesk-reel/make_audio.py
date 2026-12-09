#!/usr/bin/env python3
"""Synthesise a 20-second soundtrack for the OrbitDesk reel (no samples, no licensed music).

Everything is generated from sine waves and filtered noise, timed to the scenes in
orbitdesk-reel.html. It is a light sound-design bed: a phone ring for the hook, a soft
pad and pulse under the product scenes, and small pings on each feature moment.

Usage: python3 make_audio.py OUT.wav
"""
import sys
import wave
import numpy as np

SR = 44100
DUR = 20.0
N = int(SR * DUR)
rng = np.random.default_rng(11)


def t_arr(length):
    return np.arange(int(length * SR)) / SR


def place(bus, sig, at, gain=1.0, pan=0.0):
    """Mix mono `sig` into stereo `bus` at time `at` seconds. pan -1..1."""
    i = int(at * SR)
    if i >= bus.shape[0]:
        return
    sig = sig[: bus.shape[0] - i]
    l = gain * np.cos((pan + 1) * np.pi / 4)
    r = gain * np.sin((pan + 1) * np.pi / 4)
    bus[i:i + len(sig), 0] += sig * l
    bus[i:i + len(sig), 1] += sig * r


def onepole_lp(x, cutoff):
    """One-pole low-pass with a per-sample cutoff array (Hz)."""
    a = 1 - np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    s = 0.0
    for i in range(len(x)):
        s += a[i] * (x[i] - s)
        y[i] = s
    return y


def whoosh(length=0.5, up=True):
    n = int(length * SR)
    noise = rng.standard_normal(n)
    k = np.linspace(0, 1, n)
    cutoff = (300 + 5200 * k ** 1.5) if up else (5500 - 5200 * k ** 0.7)
    y = onepole_lp(noise, cutoff)
    y = y - onepole_lp(y, np.full(n, 140.0))  # remove rumble
    env = np.sin(np.pi * np.clip(k, 0, 1)) ** 1.6
    return y * env * 0.5


def ping(freq, length=0.6, bright=1.0):
    t = t_arr(length)
    env = np.exp(-t * 7.5) * np.minimum(1, t / 0.004)
    y = (np.sin(2 * np.pi * freq * t)
         + 0.32 * bright * np.sin(2 * np.pi * freq * 2.01 * t) * np.exp(-t * 6)
         + 0.12 * bright * np.sin(2 * np.pi * freq * 3.99 * t) * np.exp(-t * 11))
    return y * env * 0.5


def chime(freq, length=1.4):
    t = t_arr(length)
    env = np.exp(-t * 3.2) * np.minimum(1, t / 0.006)
    y = (np.sin(2 * np.pi * freq * t) + 0.5 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 2)
         + 0.25 * np.sin(2 * np.pi * freq * 3.0 * t) * np.exp(-t * 3) + 0.15 * np.sin(2 * np.pi * freq * 5.0 * t) * np.exp(-t * 5))
    return y * env * 0.4


def kick(length=0.28):
    t = t_arr(length)
    f = 48 + 90 * np.exp(-t * 38)
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t * 11) * 0.9


def hat(length=0.06):
    n = int(length * SR)
    x = rng.standard_normal(n)
    x = x - onepole_lp(x, np.full(n, 6000.0))
    return x * np.exp(-np.arange(n) / SR * 70) * 0.35


def impact(length=1.6):
    t = t_arr(length)
    f = 38 + 60 * np.exp(-t * 6)
    ph = 2 * np.pi * np.cumsum(f) / SR
    sub = np.sin(ph) * np.exp(-t * 2.4)
    n = len(t)
    nz = onepole_lp(rng.standard_normal(n), np.full(n, 1400.0)) * np.exp(-t * 7)
    return (sub * 0.9 + nz * 0.35)


def ring(length):
    """Classic two-tone phone ring burst."""
    t = t_arr(length)
    mod = 0.62 + 0.38 * np.sign(np.sin(2 * np.pi * 17 * t))
    y = (np.sin(2 * np.pi * 440 * t) + np.sin(2 * np.pi * 480 * t)) * 0.5 * mod
    env = np.minimum(1, t / 0.012) * np.minimum(1, (length - t) / 0.03)
    return y * env * 0.55


def pad(chord, length, level=1.0):
    t = t_arr(length)
    y = np.zeros_like(t)
    for f in chord:
        for det in (-0.0035, 0.0, 0.0035):
            ff = f * (1 + det)
            y += (np.sin(2 * np.pi * ff * t) + 0.38 * np.sin(2 * np.pi * 2 * ff * t)
                  + 0.14 * np.sin(2 * np.pi * 3 * ff * t))
    y /= len(chord) * 3
    env = np.minimum(1, t / 0.7) * np.minimum(1, (length - t) / 0.9)
    trem = 0.92 + 0.08 * np.sin(2 * np.pi * 0.35 * t)
    return y * env * trem * level


def riser(length):
    n = int(length * SR)
    k = np.linspace(0, 1, n)
    nz = rng.standard_normal(n)
    y = onepole_lp(nz, 400 + 6500 * k ** 2)
    f = 220 * (1 + 2.2 * k ** 2)
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.35
    return (y * 0.6 + tone) * (k ** 2.2)


sfx = np.zeros((N, 2))
mus = np.zeros((N, 2))

# ---- scene times (must match SC in orbitdesk-reel.html) ----
T0 = [0.0, 2.1, 4.2, 7.2, 9.8, 12.2, 14.7, 17.2]

# ---- hook: three ring bursts, rising tension ----
for a, b in [(0.0, 0.55), (0.8, 1.35), (1.6, 2.1)]:
    place(sfx, ring(b - a), a, 0.55, 0.0)
place(sfx, riser(0.9), 1.2, 0.5)

# ---- reveal: impact + star chime ----
place(sfx, impact(), 2.1, 0.9)
place(sfx, whoosh(0.45, up=False), 2.0, 0.55)
place(sfx, chime(1318.5), 2.58, 0.5, 0.15)   # E6, star pop
place(sfx, chime(880.0), 2.64, 0.35, -0.15)  # A5

# ---- scene transitions ----
for t0 in T0[2:7]:
    place(sfx, whoosh(0.42), t0 - 0.1, 0.5)

# ---- F1 chat pings (4.2) ----
place(sfx, ping(659.3), 4.65, 0.55, -0.35)   # caller E5
place(sfx, ping(880.0), 5.20, 0.60, 0.35)    # assistant A5
place(sfx, ping(659.3), 5.80, 0.55, -0.35)
place(sfx, chime(1174.7, 1.2), 6.25, 0.55)   # booked, D6

# ---- F2 routing arrivals (7.2) ----
for k, f in enumerate([523.3, 659.3, 784.0]):    # C5 E5 G5
    place(sfx, ping(f), 7.2 + 0.45 + 0.5 + k * 0.35, 0.6, (k - 1) * 0.3)

# ---- F3 tiles (9.8): soft ticks climbing a pentatonic scale ----
pent = [440.0, 523.3, 587.3, 659.3, 784.0, 880.0]
for i in range(12):
    place(sfx, ping(pent[i % 6] * (2 if i >= 6 else 1) * 0.5, 0.25, 0.4), 9.8 + 0.35 + i * 0.085, 0.22, ((i % 3) - 1) * 0.5)

# ---- F4 messages (12.2) ----
place(sfx, ping(659.3), 12.9, 0.5, -0.3)
place(sfx, ping(880.0), 13.2, 0.55, 0.3)
place(sfx, ping(587.3), 13.65, 0.5, 0.3)
place(sfx, ping(784.0), 14.0, 0.5, -0.3)

# ---- F5 mission control (14.7) ----
place(sfx, ping(1046.5, 0.5), 14.7 + 0.8, 0.6, 0.2)    # approve 1
place(sfx, ping(1318.5, 0.5), 14.7 + 1.35, 0.6, -0.2)  # approve 2
for k, tt in enumerate([0.9, 1.2, 1.5, 1.8]):
    place(sfx, ping(392.0 * (1 + 0.12 * k), 0.2, 0.3), 14.7 + tt, 0.25, 0.0)

# ---- end card (17.2) ----
place(sfx, riser(0.8), 16.4, 0.7)
place(sfx, impact(), 17.2, 1.0)
place(sfx, chime(1046.5, 1.8), 17.34, 0.55, -0.1)
place(sfx, chime(1568.0, 1.8), 17.40, 0.4, 0.1)
place(sfx, chime(1318.5, 1.6), 17.95, 0.35, 0.0)   # CTA

# ---- music: pad + gentle pulse ----
CH = {
    'Am': [110.0, 164.8, 220.0, 261.6],
    'F':  [87.3, 174.6, 220.0, 261.6],
    'C':  [130.8, 196.0, 261.6, 329.6],
    'G':  [98.0, 146.8, 196.0, 246.9],
}
for chord, at, ln in [('Am', 2.1, 2.7), ('F', 4.6, 2.8), ('C', 7.1, 2.8), ('G', 9.6, 2.8),
                      ('Am', 12.1, 2.8), ('F', 14.6, 2.8), ('C', 17.1, 2.9)]:
    place(mus, pad(CH[chord], ln), at, 0.55, 0.0)
# hook drone
place(mus, pad([55.0, 82.4], 2.3, 1.0), 0.0, 0.35, 0.0)
# pulse
b = 2.1
while b < 17.1:
    place(mus, kick(), b, 0.30)
    if b >= 4.2:
        place(mus, hat(), b + 0.25, 0.18, 0.2)
    b += 0.5
place(mus, kick(), 17.2, 0.4)

# ---- simple echo on sfx for space ----
def echo(x, taps):
    y = x.copy()
    for d, g in taps:
        k = int(d * SR)
        y[k:] += g * x[:-k]
    return y

sfx = echo(sfx, [(0.17, 0.22), (0.34, 0.12), (0.51, 0.06)])

mix = sfx * 0.9 + mus * 0.8
# soft limiter and master fades
mix = np.tanh(mix * 1.15) / np.tanh(1.15)
fade_in = np.minimum(1, np.arange(N) / (0.01 * SR))
fade_out = np.minimum(1, (N - np.arange(N)) / (0.9 * SR))
mix *= (fade_in * fade_out)[:, None]
peak = np.max(np.abs(mix))
mix *= 0.89 / peak
out = (mix * 32767).astype('<i2')

path = sys.argv[1] if len(sys.argv) > 1 else 'orbitdesk-reel-soundtrack.wav'
with wave.open(path, 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(out.tobytes())
rms = float(np.sqrt(np.mean(mix ** 2)))
print(f'wrote {path}: {DUR:.1f} s, peak {20*np.log10(np.max(np.abs(mix))):.1f} dBFS, rms {20*np.log10(rms):.1f} dBFS')
