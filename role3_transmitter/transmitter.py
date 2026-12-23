"""Role 3: Create BPSK acoustic transmission WAV files."""
from pathlib import Path
import numpy as np
from scipy.signal import chirp
from scipy.io import wavfile
from settings import *

def text_to_bits(text):
    return np.unpackbits(np.frombuffer(text.encode("utf-8"), dtype=np.uint8))

def silence(duration):
    return np.zeros(round(FS * duration))

def preamble():
    t = np.arange(round(FS * PREAMBLE_DURATION)) / FS
    return AMPLITUDE * chirp(t, f0=CHIRP_F0, f1=CHIRP_F1, t1=PREAMBLE_DURATION, method="linear")

def modulate(bits, rate):
    if rate not in RATES:
        raise ValueError("Unsupported symbol rate")
    bits = np.asarray(bits, dtype=np.int16)
    t = np.arange(FS // rate) / FS
    carrier = AMPLITUDE * np.cos(2 * np.pi * FC * t)
    return ((2 * bits - 1)[:, None] * carrier).ravel()

def packet(bits, rate):
    bits = np.asarray(bits, dtype=np.uint8)
    if len(bits) > DATA_BITS:
        raise ValueError("Packet exceeds 50 bits")
    bits = np.pad(bits, (0, DATA_BITS - len(bits)))
    return np.concatenate((preamble(), modulate(KNOWN_BITS, rate),
                           modulate(bits, rate), silence(PACKET_SILENCE)))

def waveform(bits, rate):
    parts = [silence(FILE_SILENCE)]
    parts.extend(packet(bits[i:i+DATA_BITS], rate) for i in range(0, len(bits), DATA_BITS))
    parts.append(silence(FILE_SILENCE))
    return np.concatenate(parts)

def save_wav(path, bits, rate):
    samples = waveform(bits, rate)
    pcm = np.rint(samples * 32767).astype(np.int16)
    wavfile.write(path, FS, pcm)
    print(f"{path.name}: {len(samples)/FS:.2f} seconds")

def main():
    out = Path(__file__).resolve().parent / "output"
    out.mkdir(exist_ok=True)
    bits = np.random.default_rng(SEED).integers(0, 2, size=1000, dtype=np.uint8)
    np.savetxt(out / "test_bits.txt", bits, fmt="%d")
    repeated = np.tile(bits, REPEATS)
    for rate in RATES:
        save_wav(out / f"bpsk_{rate}.wav", repeated, rate)
    save_wav(out / "hi.wav", text_to_bits("Hi"), 100)
    print("Done! Files saved in:", out)
if __name__ == "__main__":
    main()
