# Builds mix.wav: voiceover + original synthesized score + soft sfx. Usage: python3 audio.py <scratchdir>
import sys, json, numpy as np, soundfile as sf
D = sys.argv[1]; SR = 48000
TL = json.load(open(f'{D}/timeline.json')); END = TL['end']; S = {k: v['start'] for k, v in TL['scenes'].items()}; R = {k: v.get('rate', 1) for k, v in TL['scenes'].items()}
N = int(END * SR) + SR; rng = np.random.default_rng(7)
t_all = np.arange(N) / SR

def resample(x, sr):  # linear is fine for speech 24k -> 48k
    return np.interp(np.arange(int(len(x) * SR / sr)) * sr / SR, np.arange(len(x)), x)

def place(buf, x, at, g=1.0):
    i = int(at * SR); x = x[:max(0, len(buf) - i)]; buf[i:i + len(x)] += g * x

def fft_conv(x, h):
    n = 1 << int(np.ceil(np.log2(len(x) + len(h))))
    return np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(h, n), n)[:len(x)]

from scipy.signal import lfilter, butter, fftconvolve
def lowpass(x, fc):
    bb, aa = butter(2, fc / (SR / 2)); return lfilter(bb, aa, x)

# ---------------- voiceover ----------------
vo = np.zeros(N); voice_on = np.zeros(N)
VO_AT = TL['voAt']
for i, at in enumerate(VO_AT, 1):
    x, sr = sf.read(f'{D}/vo/s{i}.wav'); x = resample(x, sr); x = x / np.max(np.abs(x)) * 0.70
    place(vo, x, at); voice_on[int(at * SR):int(at * SR) + len(x)] = 1
    print('vo', i, round(at, 2), '->', round(at + len(x) / SR, 2))

# ---------------- score (original): D major, 84 bpm ----------------
bpm = 84; beat = 60 / bpm; bar = 4 * beat
f = lambda m: 440 * 2 ** ((m - 69) / 12)
CH = [[50, 57, 61, 64, 66], [47, 54, 57, 61, 62], [43, 50, 54, 57, 62], [45, 52, 57, 59, 64]]  # Dmaj9, Bm9, Gmaj9, Asus(add9)
pad = np.zeros(N); arp = np.zeros(N); bass = np.zeros(N)
nbars = int(END / bar) + 2
for b in range(nbars):
    t0 = b * bar; c = CH[b % 4] if t0 < S['end'] + 2 else CH[0]
    L = int((bar + 1.6) * SR); tt = np.arange(L) / SR
    env = np.minimum(1, tt / 0.9) * np.minimum(1, np.maximum(0, (bar + 1.6 - tt) / 1.6))
    for m in c:
        for det in (-0.07, 0.07):
            fr = f(m + 12) * 2 ** (det / 12)
            w = np.sin(2 * np.pi * fr * tt) + 0.25 * np.sin(4 * np.pi * fr * tt) + 0.08 * np.sin(6 * np.pi * fr * tt)
            place(pad, w * env * 0.05, t0)
    bl = int(bar * SR); bt = np.arange(bl) / SR
    benv = np.minimum(1, bt / 0.05) * np.exp(-bt / 1.6)
    place(bass, np.sin(2 * np.pi * f(c[0] - 12) * bt) * benv * 0.22, t0)
    # plucked arpeggio, eighth notes, from the product scenes on
    if S['s2'] - 0.2 <= t0 < END - 3:
        seq = [c[0] + 24, c[2] + 12, c[3] + 12, c[4] + 12, c[2] + 24, c[4] + 12, c[3] + 12, c[2] + 12]
        for k, m in enumerate(seq):
            pl = int(0.9 * SR); pt = np.arange(pl) / SR; fr = f(m)
            w = (np.sin(2 * np.pi * fr * pt) + 0.3 * np.sin(4 * np.pi * fr * pt) * np.exp(-pt / 0.08)) * np.exp(-pt / 0.32) * np.minimum(1, pt / 0.004)
            place(arp, w * (0.06 if k % 2 == 0 else 0.045), t0 + k * beat / 2)
pad = lowpass(pad, 1800); arp = lowpass(arp, 3800)
mus = pad + arp + bass
# soft section dynamics: intro a touch quieter, montage lifts, ending resolves
dyn = 0.75 + 0.25 * np.clip((t_all - S['s2'] + 1) / 2, 0, 1)
dyn *= np.clip(t_all / 1.5, 0, 1) * np.clip((END - t_all) / 4.0, 0, 1)
mus *= dyn
# reverb
ir_t = np.arange(int(2.2 * SR)) / SR; ir = rng.standard_normal(len(ir_t)) * np.exp(-ir_t / 0.55); ir[0] = 0
wet = fftconvolve(mus, ir)[:len(mus)]; wet = wet / np.max(np.abs(wet)) * np.max(np.abs(mus))
mus = 0.75 * mus + 0.35 * wet
# duck under the voice (smooth)
k = int(0.25 * SR); sm = np.convolve(voice_on, np.ones(k) / k, mode='same')
mus *= 1 - 0.55 * sm
mus = mus / np.max(np.abs(mus)) * 0.21

# ---------------- sfx ----------------
fx = np.zeros(N)
def whoosh(at, dur=0.9, g=0.12):
    L = int(dur * SR); tt = np.arange(L) / SR; n = rng.standard_normal(L)
    sweep = 300 + 2500 * np.sin(np.pi * tt / dur) ** 2
    y = np.zeros(L)
    for i in range(0, L, 512):  # band sweep, piecewise
        bb, aa = butter(2, [max(80, sweep[i] * .5) / (SR / 2), min(sweep[i] * 1.6, 20000) / (SR / 2)], 'band')
        y[i:i + 512] = lfilter(bb, aa, n[max(0, i - 2048):i + 512])[-len(n[i:i + 512]):]
    env = np.sin(np.pi * tt / dur) ** 2
    place(fx, y * env / np.max(np.abs(y)) * g, at - dur / 2)
def click(at, g=0.10):
    L = int(0.06 * SR); tt = np.arange(L) / SR
    y = (np.sin(2 * np.pi * 1800 * tt) * np.exp(-tt / 0.006) + 0.6 * np.sin(2 * np.pi * 180 * tt) * np.exp(-tt / 0.02))
    place(fx, y * g, at)
def tick(at, g=0.025):
    L = int(0.03 * SR); tt = np.arange(L) / SR
    place(fx, rng.standard_normal(L) * np.exp(-tt / 0.004) * g, at)
def chime(at, g=0.07):
    L = int(2.5 * SR); tt = np.arange(L) / SR
    y = sum(a * np.sin(2 * np.pi * f(m) * tt) * np.exp(-tt / d) for m, a, d in [(74, 1, .9), (81, .6, .7), (86, .35, .5)])
    place(fx, y * np.minimum(1, tt / 0.01) * g, at)

whoosh(S['s2'] - .3, 1.0, 0.11)
for k in ('s3', 's4', 's5', 's6'): whoosh(S[k], 0.7, 0.05)
whoosh(S['price'], 1.0, 0.09); whoosh(S['end'] + 0.6, 1.4, 0.09)
chime(1.6); chime(S['end'] + 3.1, 0.06)
at = lambda k, f: S[k] + f / (30 * R[k])   # capture frame -> video time
CLICKS = {'s2': (55, 105, 354), 's3': (214, 259, 339), 's4': (31, 127, 185, 239, 287, 329), 's5': (31, 111, 207), 's6': (61, 111)}
TYPING = {'s3': [(264, 302)], 's4': [(36, 91), (190, 203)], 's5': [(36, 75)]}
for k, fs in CLICKS.items():
    for f in fs: click(at(k, f))
for k, spans in TYPING.items():
    for a0, a1 in spans:
        for f in range(a0, a1): tick(at(k, f))

mix = vo + mus + fx
mix = mix / np.max(np.abs(mix)) * 0.89
sf.write(f'{D}/mix.wav', np.stack([mix, mix], 1)[:int(END * SR)], SR, subtype='PCM_24')
print('ok', END)
