"""
Role 4 - BPSK acoustic receiver.

Turns a WAV recording of the Role 3 transmitter back into bits (and text).

Signal format (all values come from role3_transmitter/settings.py):

    [1 s silence] [packet] [packet] ... [packet] [1 s silence]

    packet = [chirp preamble 0.1 s][8 known bits][50 data bits][0.2 s silence]

    bit 1 -> +A*cos(2*pi*FC*t),  bit 0 -> -A*cos(2*pi*FC*t)
    Every symbol holds an integer number of carrier cycles, so each symbol
    starts at carrier phase 0.

Receiver pipeline (one function per step, see receive()):

    a) load_wav()        read WAV -> mono float in [-1, 1] at FS (resample if needed)
       bandpass()        remove hum / rumble / hiss outside the signal band
    b) find_preambles()  cross-correlate with the known chirp, pick one peak per packet
    c) estimate_phase()  per packet: carrier phase from the 8 known bits
    d) receive()         per data symbol: correlate with the phase-shifted cosine,
                         decide 1 if the result is positive, 0 otherwise

Usage:
    py receiver.py <file.wav> <rate>
or from Python:
    from receiver import decode
    bits, text = decode("recording.wav", 100)
"""
from __future__ import annotations

import sys
import warnings
from dataclasses import dataclass
from math import gcd
from pathlib import Path
from typing import NamedTuple

import numpy as np
from scipy.io import wavfile
from scipy.signal import (butter, correlate, find_peaks, hilbert,
                          resample_poly, sosfiltfilt)

# ---------------------------------------------------------------------------
# Shared parameters
# ---------------------------------------------------------------------------
# We import Role 3's settings (and their preamble generator) instead of copying
# the numbers. If Role 3 changes a value, the receiver follows automatically.
_TX_DIR = Path(__file__).resolve().parent.parent / "role3_transmitter"
if str(_TX_DIR) not in sys.path:
    sys.path.insert(0, str(_TX_DIR))

# Don't let Python write a __pycache__ folder into Role 3's directory: that
# folder belongs to Role 3 and we only read from it.
_old_dont_write = sys.dont_write_bytecode
sys.dont_write_bytecode = True
try:
    import settings as S                                # noqa: E402
    from transmitter import preamble as _tx_preamble    # noqa: E402
finally:
    sys.dont_write_bytecode = _old_dont_write

PREAMBLE_LEN = round(S.FS * S.PREAMBLE_DURATION)     # samples in the chirp
N_KNOWN = len(S.KNOWN_BITS)                          # known bits per packet
SYMBOLS_PER_PACKET = N_KNOWN + S.DATA_BITS           # known + data symbols

# Detection tuning (receiver-side choices, not part of the shared format).
PEAK_THRESHOLD_RATIO = 0.5     # a preamble peak must reach 50 % of the strongest
PEAK_MIN_OVER_MEDIAN = 4.0     # ...and stand clearly above the noise floor
BANDPASS_MARGIN_HZ = 500       # extra room around the signal band
BANDPASS_ORDER = 4
INDEX_TOL_S = 0.002            # a preamble must sit within 2 ms of the packet grid
MAX_CLOCK_PPM = 200            # largest laptop/phone clock offset we allow for


def samples_per_symbol(rate: int) -> int:
    """Number of samples in one symbol at the given symbol rate."""
    if rate not in S.RATES:
        raise ValueError(f"Unsupported symbol rate {rate}; expected one of {S.RATES}")
    if S.FS % rate:
        raise ValueError(f"FS={S.FS} is not a multiple of rate={rate}")
    return S.FS // rate


def packet_length(rate: int) -> int:
    """Samples from one preamble start to the next (includes the 0.2 s gap)."""
    return (PREAMBLE_LEN + SYMBOLS_PER_PACKET * samples_per_symbol(rate)
            + round(S.FS * S.PACKET_SILENCE))


# ---------------------------------------------------------------------------
# a) Reading the recording
# ---------------------------------------------------------------------------
def _to_float(data: np.ndarray) -> np.ndarray:
    """Convert WAV samples of any common dtype to float in [-1, 1].

    We scale by the format's full-scale value (not by the loudest sample),
    so a quiet recording still looks quiet in the debug plots. The bit
    decisions only use signs and ratios, so the absolute level does not matter.
    """
    if data.dtype == np.uint8:                       # 8-bit WAV is unsigned
        return (data.astype(np.float64) - 128.0) / 128.0
    if np.issubdtype(data.dtype, np.integer):        # int16 / int32 (24-bit is read as int32)
        return data.astype(np.float64) / -np.iinfo(data.dtype).min
    x = data.astype(np.float64)                      # float WAV
    peak = np.max(np.abs(x)) if x.size else 0.0
    return x / peak if peak > 1.0 else x


def load_wav(path) -> np.ndarray:
    """Read a WAV file and return mono float samples in [-1, 1] at S.FS."""
    fs, data = wavfile.read(path)
    x = _to_float(data)

    # Phones often record in stereo. Both channels hear the same sound,
    # so averaging them loses nothing and slightly reduces noise.
    if x.ndim == 2:
        x = x.mean(axis=1)

    # All our templates (chirp, carrier, symbol length) assume S.FS. A phone
    # might record at 44.1 kHz, so convert with a polyphase resampler
    # (exact rational ratio, built-in anti-aliasing filter).
    if fs != S.FS:
        warnings.warn(f"{Path(path).name}: sample rate is {fs} Hz, expected {S.FS} Hz; "
                      f"resampling to {S.FS} Hz", stacklevel=2)
        g = gcd(S.FS, fs)
        x = resample_poly(x, S.FS // g, fs // g)
    return x


def bandpass(x: np.ndarray) -> np.ndarray:
    """Keep only the band that contains the chirp and the BPSK signal.

    Real recordings contain low-frequency hum and handling noise and
    high-frequency hiss. Removing them makes the preamble peaks cleaner.
    sosfiltfilt filters forwards and backwards, so the result has zero phase
    shift and zero delay: it does not move the packet timing or the carrier phase.
    """
    max_rate = max(S.RATES)
    lo = max(min(S.CHIRP_F0, S.FC - max_rate) - BANDPASS_MARGIN_HZ, 20)
    hi = min(max(S.CHIRP_F1, S.FC + max_rate) + BANDPASS_MARGIN_HZ, 0.45 * S.FS)
    sos = butter(BANDPASS_ORDER, [lo, hi], btype="bandpass", fs=S.FS, output="sos")
    return sosfiltfilt(sos, x)


# ---------------------------------------------------------------------------
# b) Finding the packets
# ---------------------------------------------------------------------------
def preamble_template() -> np.ndarray:
    """The exact chirp Role 3 transmits (generated by their own code)."""
    return _tx_preamble()


def preamble_correlation(x: np.ndarray) -> np.ndarray:
    """Matched-filter output for the chirp: |cross-correlation| at every lag.

    We correlate with the *analytic* chirp (chirp + j*Hilbert(chirp)) and take
    the magnitude. That gives the envelope of the correlation, which peaks
    exactly where the preamble starts even if the speaker/microphone path
    shifts the phase of the signal. A plain real correlation would oscillate
    and its highest sample could land a fraction of a carrier cycle off.

    Index k of the output means "a preamble starting at sample k".
    """
    template = hilbert(preamble_template())
    corr = correlate(x, template, mode="valid", method="fft")   # FFT: fast for long files
    # Normalise so a clean, full-scale-matched preamble gives about the
    # preamble's amplitude (handy for reading the plots).
    return np.abs(corr) / (np.sum(preamble_template() ** 2) / S.AMPLITUDE)


def find_preambles(x: np.ndarray, rate: int):
    """Return (packet start indices, correlation envelope, threshold).

    There are many packets per file, so we need *all* the peaks, not just the
    biggest one:
      * height: a real preamble peak must reach PEAK_THRESHOLD_RATIO of the
        strongest peak and be well above the median (the noise floor), so a
        file with no signal does not produce fake packets;
      * distance: within one preamble length (0.1 s) only the strongest peak
        is kept. This removes the chirp's own side lobes and duplicate peaks
        next to a real one. We deliberately do NOT use a whole packet length
        here: then a strong false peak could hide a real packet up to 0.7 s
        away. Off-grid false peaks are removed later by index_packets();
      * a packet must fit completely inside the recording.
    """
    env = preamble_correlation(x)
    threshold = max(PEAK_THRESHOLD_RATIO * env.max(),
                    PEAK_MIN_OVER_MEDIAN * np.median(env))
    peaks, _ = find_peaks(env, height=threshold, distance=PREAMBLE_LEN)

    needed = PREAMBLE_LEN + SYMBOLS_PER_PACKET * samples_per_symbol(rate)
    peaks = peaks[peaks + needed <= len(x)]
    return peaks, env, threshold


def index_packets(starts, rate, tol=None, max_ppm=MAX_CLOCK_PPM):
    """Give every detected preamble its packet number, and reject false ones.

    Why: packets are sent on a fixed grid, one every packet_length(rate)
    samples. If we just numbered detections 0, 1, 2, ..., one missed packet
    would shift the numbers (and the bits) of every later packet. Instead
    we compute the number from the position:

        index = round((start - first_start) / spacing)

    Steps:
      1. Choose the grid: try each detection as the anchor and count how many
         others lie on its grid (within `tol`, plus `max_ppm` of slack for the
         clock offset). The anchor with the most votes wins, so a false peak
         cannot become the reference.
      2. Fit start = s0 + index * spacing through those packets (least squares).
         The fitted spacing absorbs the laptop/phone clock offset; we also
         report it in ppm.
      3. Re-number with the fitted grid. Detections more than `tol` off the grid
         are false detections. Numbers start at 0 for the earliest real packet.

    Returns (index, is_packet, clock_ppm):
      index     : (N,) int, packet number (meaningless where is_packet is False)
      is_packet : (N,) bool, False for false detections
      clock_ppm : estimated recording clock offset, NaN with fewer than 2 packets

    Limitation: the format has no packet counter, so the numbering is relative
    to the first packet *we found*. If the very first packet was missed,
    every index is one too small. Nothing in the signal can tell us that.
    """
    starts = np.asarray(starts, dtype=np.float64)
    n = len(starts)
    if n == 0:
        return np.zeros(0, int), np.zeros(0, bool), np.nan
    spacing = float(packet_length(rate))
    tol = INDEX_TOL_S * S.FS if tol is None else tol

    # 1. every detection as anchor (N x N, N is at most a few dozen)
    d = starts[None, :] - starts[:, None]
    m = np.round(d / spacing)
    on_grid = np.abs(d - m * spacing) <= tol + max_ppm * 1e-6 * np.abs(d)
    a = int(np.argmax(on_grid.sum(axis=1)))
    members = on_grid[a]

    # 2. straight-line fit through the packets on that grid
    if members.sum() >= 2:
        spacing, s0 = np.polyfit(m[a][members], starts[members], 1)
        clock_ppm = (spacing / packet_length(rate) - 1) * 1e6
    else:
        s0, clock_ppm = starts[a], np.nan

    # 3. final numbering with the fitted grid and the tight tolerance
    idx = np.round((starts - s0) / spacing).astype(int)
    is_packet = np.abs(starts - (s0 + idx * spacing)) <= tol
    idx = idx - idx[is_packet].min()
    return idx, is_packet, clock_ppm


# ---------------------------------------------------------------------------
# c) Carrier phase estimation (Role 5 also works on this function)
# ---------------------------------------------------------------------------
def estimate_phase(known_segments, known_bits=S.KNOWN_BITS, fc=S.FC, fs=S.FS):
    """Estimate the carrier phase of one packet from its known bits.

    Parameters
    ----------
    known_segments : array (..., n_known, Ns)
        The received samples of the known symbols, one row per symbol, each
        row starting at the symbol boundary. Extra leading dimensions (e.g.
        one per packet) are allowed, and then one phase per packet is returned.
    known_bits : sequence of 0/1
        The bits the transmitter put there (S.KNOWN_BITS).

    Returns
    -------
    phase : float or array (...)   in radians, in (-pi, pi]

    Why this works
    --------------
    The received symbol k is about r[n] = A * s_k * cos(w n + phi), where s_k = +-1
    and phi is unknown (propagation delay, speaker/mic phase response, the
    clock offset between laptop and phone...). Correlating with cos and sin:

        sum_n r[n] cos(w n) ~=  A s_k (Ns/2) cos(phi)
        sum_n r[n] sin(w n) ~= -A s_k (Ns/2) sin(phi)

    Multiplying by the known s_k removes the data sign (s_k^2 = 1) and summing
    over all known symbols averages out the noise:

        C = sum_k s_k * (cos correlation) ~  K cos(phi)
        S = sum_k s_k * (sin correlation) ~ -K sin(phi)
        phi = atan2(-S, C)

    Because we know the bits, there is no 180-degree ambiguity (which plain
    BPSK would otherwise have).
    """
    segs = np.asarray(known_segments, dtype=np.float64)
    n = np.arange(segs.shape[-1])
    cos_ref = np.cos(2 * np.pi * fc * n / fs)
    sin_ref = np.sin(2 * np.pi * fc * n / fs)
    symbols = 2 * np.asarray(known_bits, dtype=np.float64) - 1     # 1 -> +1, 0 -> -1

    i_corr = segs @ cos_ref                       # (..., n_known)
    q_corr = segs @ sin_ref
    C = np.sum(symbols * i_corr, axis=-1)
    S_ = np.sum(symbols * q_corr, axis=-1)
    return np.arctan2(-S_, C)


# ---------------------------------------------------------------------------
# d) Symbol decisions + the whole pipeline
# ---------------------------------------------------------------------------
@dataclass
class Packet:
    """Result for one received packet."""
    index: int                   # packet number from its position (0 = first packet found)
    start: int                   # sample position of the preamble start
    phase: float                 # estimated carrier phase [rad]
    bits: np.ndarray             # (50,) decoded data bits


class DecodeResult(NamedTuple):
    """What decode() returns. Unpack it as: bits, text, packets, false_detections"""
    bits: np.ndarray             # data bits of all packets, in index order
    text: str | None             # UTF-8 text, or None
    packets: list                # list[Packet], sorted by index
    false_detections: np.ndarray  # sample positions of rejected preamble peaks


@dataclass
class ReceiverResult:
    """Everything the receiver computed, kept for testing and debug plots.

    The per-packet arrays only contain real packets (false detections removed),
    sorted by packet index.
    """
    samples: np.ndarray          # band-passed input signal
    rate: int
    packet_starts: np.ndarray    # (P,) sample index of each preamble start
    packet_index: np.ndarray     # (P,) packet number, from the position (gaps = missed packets)
    false_starts: np.ndarray     # peaks above threshold that are not on the packet grid
    clock_ppm: float             # estimated clock offset of the recording (NaN if < 2 packets)
    corr_envelope: np.ndarray    # preamble correlation envelope
    threshold: float             # detection threshold used on corr_envelope
    phases: np.ndarray           # (P,) estimated carrier phase per packet [rad]
    symbol_corr: np.ndarray      # (P, 58) correlation per symbol, scaled so a
                                 # clean symbol gives about +-amplitude
    known_errors: np.ndarray     # (P,) known bits decided wrongly (health check, should be 0)
    packet_bits: np.ndarray      # (P, 50) decoded data bits per packet
    text: str | None             # UTF-8 text of all packets in order, or None

    @property
    def bits(self) -> np.ndarray:
        """All data bits, packets in index order. A missed packet leaves a gap
        that this flat array cannot show: compare per packet instead."""
        return self.packet_bits.ravel()

    def packets(self) -> list:
        return [Packet(int(i), int(s), float(p), b) for i, s, p, b in
                zip(self.packet_index, self.packet_starts, self.phases, self.packet_bits)]


def symbol_segments(x: np.ndarray, starts: np.ndarray, rate: int) -> np.ndarray:
    """Cut every symbol of every packet out of x in one go: shape (P, 58, Ns).

    Symbol k of a packet starting at p occupies
    x[p + PREAMBLE_LEN + k*Ns : p + PREAMBLE_LEN + (k+1)*Ns].
    Building an index array instead of looping keeps it vectorised.
    """
    ns = samples_per_symbol(rate)
    idx = (np.asarray(starts)[:, None, None] + PREAMBLE_LEN
           + (np.arange(SYMBOLS_PER_PACKET) * ns)[None, :, None]
           + np.arange(ns)[None, None, :])
    return x[idx]


def bits_to_text(bits) -> str | None:
    """Bits (MSB first, as np.unpackbits) -> UTF-8 text.

    The packet is always padded to 50 bits with zeros and the format carries no
    length field, so we drop trailing zero bytes. Limitation: a message that
    really ends in a 0x00 byte loses it. Returns None if the remaining bytes are
    empty or are not valid UTF-8 (e.g. random test bits).
    """
    bits = np.asarray(bits, dtype=np.uint8)
    bits = bits[: len(bits) // 8 * 8]                # whole bytes only
    data = np.packbits(bits).tobytes().rstrip(b"\x00")
    if not data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def receive(x: np.ndarray, rate: int) -> ReceiverResult:
    """Run the whole receiver on samples that are already mono float at S.FS."""
    ns = samples_per_symbol(rate)
    x = bandpass(np.asarray(x, dtype=np.float64))

    # b) where do the packets start, and which packet number is each one?
    peaks, env, threshold = find_preambles(x, rate)
    index, is_packet, clock_ppm = index_packets(peaks, rate)
    order = np.argsort(index[is_packet], kind="stable")
    starts = peaks[is_packet][order]
    index = index[is_packet][order]
    false_starts = peaks[~is_packet]
    if len(starts) == 0:
        warnings.warn("No preamble found: no packets decoded", stacklevel=2)
        return ReceiverResult(x, rate, starts, index, false_starts, clock_ppm, env,
                              threshold, np.zeros(0), np.zeros((0, SYMBOLS_PER_PACKET)),
                              np.zeros(0, int), np.zeros((0, S.DATA_BITS), np.uint8), None)

    segs = symbol_segments(x, starts, rate)          # (P, 58, Ns)

    # c) a separate phase for every packet. Laptop and phone clocks differ
    # slightly (tens of ppm), so the phase drifts during the file. Each
    # packet's preamble resets the timing, and the known bits reset the phase.
    phases = estimate_phase(segs[:, :N_KNOWN, :])    # (P,)

    # d) correlate each symbol with cos(w n + phi): the local copy of the
    # carrier, shifted by this packet's estimated phase. This is the matched
    # filter for BPSK; the sign says which bit was sent.
    n = np.arange(ns)
    ref = np.cos(2 * np.pi * S.FC * n[None, :] / S.FS + phases[:, None])   # (P, Ns)
    z = np.einsum("psn,pn->ps", segs, ref) / (ns / 2)                     # (P, 58)

    known = np.asarray(S.KNOWN_BITS, dtype=np.uint8)
    known_errors = np.sum((z[:, :N_KNOWN] > 0) != known, axis=1)

    packet_bits = (z[:, N_KNOWN:] > 0).astype(np.uint8)                   # (P, 50)
    return ReceiverResult(x, rate, starts, index, false_starts, clock_ppm, env,
                          threshold, phases, z, known_errors, packet_bits,
                          bits_to_text(packet_bits.ravel()))


def decode(wav_path, rate: int) -> DecodeResult:
    """Decode a WAV recording.

    Returns DecodeResult(bits, text, packets, false_detections):
      bits             data bits of all packets found, in packet-index order
      text             UTF-8 message, or None if the bits are not text
      packets          list of Packet(index, start, phase, bits), one per packet;
                       use packet.index to compare with what was sent, so a
                       missed packet does not shift the later ones
      false_detections sample positions of preamble peaks that were rejected
    """
    r = receive(load_wav(wav_path), rate)
    return DecodeResult(r.bits, r.text, r.packets(), r.false_starts)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print("usage: py receiver.py <file.wav> <rate>")
        return 2
    path, rate = argv[0], int(argv[1])
    r = receive(load_wav(path), rate)
    idx = r.packet_index
    gaps = sorted(set(range(idx.max() + 1)) - set(idx.tolist())) if len(idx) else []
    print(f"{Path(path).name} @ {rate} sym/s: {len(idx)} packets "
          f"(index {idx.min() if len(idx) else '-'}..{idx.max() if len(idx) else '-'}, "
          f"missing inside: {gaps or 'none'}), {len(r.false_starts)} false detections, "
          f"clock offset {r.clock_ppm:+.1f} ppm")
    if len(r.phases):
        print(f"phase per packet [deg]: min {np.degrees(r.phases.min()):.1f}, "
              f"max {np.degrees(r.phases.max()):.1f}; "
              f"known-bit errors: {int(r.known_errors.sum())}")
    print("text:", repr(r.text))
    print("bits:", "".join(map(str, r.bits[:100])) + ("..." if len(r.bits) > 100 else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
