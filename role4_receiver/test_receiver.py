"""
Tests for the Role 4 receiver (plain script, no pytest needed).

    py test_receiver.py          run test a and test b
    py test_receiver.py a        test a: decode the original WAV files (+ indexing check)
    py test_receiver.py b        test b: fake channel, BER vs noise
    py test_receiver.py c        test c: decode real recordings in ../recordings/

Every packet is compared only with the reference bits of the *same packet
index*, so a missed packet never shifts the comparison of later packets.
Missed packets, false detections and bit errors are counted separately.

BER = wrong bits / total bits compared. With zero errors we can only say
BER < 1/N, because N bits cannot measure anything smaller.
"""
from __future__ import annotations

import re
import sys
import time
from pathlib import Path

import numpy as np
from scipy.special import erfcinv

from receiver import (S, bits_to_text, decode, load_wav, packet_length,
                      preamble_template, receive, samples_per_symbol)
from channel import ebn0_db, simulate_channel, theoretical_ber
from transmitter import text_to_bits

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "role3_transmitter" / "output"
RECORDINGS = ROOT / "recordings"

# <place>_<distance>m_<rate>[_hi][_take<n>].wav, e.g. quiet_0.5m_100_take1.wav,
# quiet_0.5m_100_hi_take1.wav ("_hi" = a recording of hi.wav instead of
# bpsk_<rate>.wav) or quiet_1m_100.wav (no "_take<n>" = take 1).
NAME_PATTERN = "<place>_<distance>m_<rate>[_hi][_take<n>].wav"
RECORDING_NAME = re.compile(
    r"^(?P<place>[A-Za-z0-9-]+)_(?P<distance>\d+(?:\.\d+)?)m_(?P<rate>\d+)"
    r"(?P<hi>_hi)?(?:_take(?P<take>\d+))?\.wav$",
    re.IGNORECASE)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def format_ber(errors: int, n: int) -> str:
    if n == 0:
        return "no bits compared"
    if errors == 0:
        return f"BER < 1/{n} ({1 / n:.1e})"
    return f"BER = {errors}/{n} = {errors / n:.2e}"


def expected_packets() -> np.ndarray:
    """Reference bits of bpsk_50/100/200.wav, one row per packet: (60, 50)."""
    bits = np.tile(np.loadtxt(OUT / "test_bits.txt", dtype=int), S.REPEATS)
    return bits.reshape(-1, S.DATA_BITS)


def expected_hi_packets() -> np.ndarray:
    """hi.wav: "Hi" as bits, zero-padded to one 50-bit packet: (1, 50)."""
    b = text_to_bits("Hi")
    return np.pad(b, (0, S.DATA_BITS - len(b)))[None, :]


def compare_packets(result, ref, offset=0):
    """Compare each decoded packet with ref[index + offset].

    Returns (bit_errors, bits_compared, missed_indices, out_of_range).
    out_of_range = packets whose index falls outside the reference (must be
    an indexing problem or an extra transmission).
    """
    absolute = result.packet_index + offset
    inside = (absolute >= 0) & (absolute < len(ref))
    errors = int(np.sum(result.packet_bits[inside] != ref[absolute[inside]]))
    missed = sorted(set(range(len(ref))) - set(absolute[inside].tolist()))
    return errors, int(inside.sum()) * S.DATA_BITS, missed, int((~inside).sum())


def implied_ebn0_db(ber: float) -> float:
    """Invert BER = 0.5*erfc(sqrt(Eb/N0)): the Eb/N0 an ideal receiver would
    need for the measured BER. Comparing it with the real Eb/N0 gives the loss."""
    if not 0 < ber < 0.5:
        return np.nan
    return 10 * np.log10(erfcinv(2 * ber) ** 2)


# ---------------------------------------------------------------------------
# test a
# ---------------------------------------------------------------------------
def test_a() -> bool:
    print("=" * 78)
    print("TEST A: decode the transmitter's WAV files directly (no channel)")
    print("=" * 78)
    ok = True
    ref = expected_packets()
    for rate in S.RATES:
        r = receive(load_wav(OUT / f"bpsk_{rate}.wav"), rate)
        err, n, missed, outside = compare_packets(r, ref)
        good = err == 0 and not missed and not outside and len(r.false_starts) == 0
        ok &= good
        print(f"bpsk_{rate}.wav: {len(r.packet_index)} packets, missed {len(missed)}, "
              f"false {len(r.false_starts)}, {err} bit errors, {format_ber(err, n)}, "
              f"text={r.text!r}  {'OK' if good else 'FAIL'}")

    bits, text, packets, false_det = decode(OUT / "hi.wav", 100)
    ref = expected_hi_packets()
    n_text = 8 * len("Hi".encode("utf-8"))
    if len(packets) != 1 or packets[0].index != 0:
        print(f"hi.wav: expected 1 packet with index 0, got {len(packets)}  FAIL")
        return False
    err = int(np.sum(packets[0].bits != ref[0]))
    data_text = bits_to_text(packets[0].bits[:n_text])
    hi_ok = err == 0 and text == "Hi" and data_text == "Hi" and len(false_det) == 0
    ok &= hi_ok
    print(f"hi.wav: all {S.DATA_BITS} bits: {err} errors, {format_ber(err, S.DATA_BITS)}")
    print(f"hi.wav: first {n_text} data bits -> {data_text!r}; decode() text -> {text!r}  "
          f"{'OK' if hi_ok else 'FAIL'}")

    ok &= test_a_indexing()
    print("TEST A:", "PASS" if ok else "FAIL")
    return ok


def test_a_indexing(rate=100, drop=(10, 31), fake_offset_s=0.05) -> bool:
    """Indexing check: delete two packets and add a fake chirp off the grid.

    Packets after a gap must keep their own index (no shift), the missing
    indices must be reported, and the fake chirp must be rejected.
    """
    x = load_wav(OUT / f"bpsk_{rate}.wav").copy()
    L, first = packet_length(rate), round(S.FS * S.FILE_SILENCE)
    for k in drop:                                   # silence packet k completely
        x[first + k * L: first + (k + 1) * L] = 0.0
    # a full-strength chirp 50 ms after where removed packet drop[0] should start:
    # strong enough to pass the threshold, but off the packet grid
    fake = first + drop[0] * L + round(fake_offset_s * S.FS)
    chirp = preamble_template()
    x[fake: fake + len(chirp)] += chirp

    r = receive(x, rate)
    err, n, missed, outside = compare_packets(r, expected_packets())
    fake_found = any(abs(s - fake) < 100 for s in r.false_starts)
    good = (err == 0 and missed == sorted(drop) and outside == 0 and fake_found
            and len(r.false_starts) == 1)
    print(f"indexing check (bpsk_{rate}, packets {list(drop)} removed, fake chirp at "
          f"{fake / S.FS:.2f} s): missed {missed}, false detections at "
          f"{[round(float(s) / S.FS, 2) for s in r.false_starts]} s, {err} bit errors in "
          f"{n // S.DATA_BITS} packets  {'OK' if good else 'FAIL'}")
    return good


# ---------------------------------------------------------------------------
# test b
# ---------------------------------------------------------------------------
def true_packet_numbers(starts, info, rate, n_packets):
    """Ground truth from the fake channel: which sent packet is at each
    position (-1 if none). Used only to *check* the receiver's indexing."""
    if len(starts) == 0:
        return np.zeros(0, int)
    original = round(S.FS * S.FILE_SILENCE) + np.arange(n_packets) * packet_length(rate)
    true_starts = original * (1 + info.ppm * 1e-6) + info.delay
    k = np.abs(np.asarray(starts)[:, None] - true_starts[None, :]).argmin(axis=1)
    near = np.abs(starts - true_starts[k]) <= samples_per_symbol(rate) // 2
    return np.where(near, k, -1)


def test_b(snrs_db=(-10, -15, -18, -21, -24, -27, -30), ppm=50.0, seed=1) -> None:
    print("=" * 78)
    print(f"TEST B: fake channel (random delay, random phase, +-{ppm:g} ppm clock "
          f"offset, white noise)")
    print("=" * 78)
    print("""\
SNR      = signal power while transmitting / noise power per sample (full band)
Eb/N0    = SNR + 10*log10(Ns/2), Ns = samples per symbol -> what sets the BER
theory   = 0.5*erfc(sqrt(Eb/N0)), ideal coherent BPSK
impl.    = Eb/N0 an ideal receiver would need for the measured BER;
loss     = Eb/N0 - impl. (how far we are from ideal; '-' when no errors)
ok       = packets decoded with the correct index; only these enter the BER
missed   = sent packets not decoded with the correct index
false    = peaks rejected by the receiver as off-grid / accepted although no packet
idx err  = real packets the receiver numbered wrongly (counted as missed, not in BER)
ppm      = clock offset estimated by the receiver / applied by the channel
The absolute numbering offset (only unknown if packet 0 is missed) is taken
from the channel's ground truth; everything else is the receiver's own result.
""")
    rng = np.random.default_rng(seed)
    ref = expected_packets()
    n_pk = len(ref)
    header = (f"{'rate':>4} {'SNR':>4} {'Eb/N0':>6} {'theory':>8}  {'measured':<28} "
              f"{'impl.':>6} {'loss':>5}  {'ok':>5} {'missed':>6} {'false':>6} "
              f"{'idx err':>7} {'ppm':>13} {'t[s]':>4}")
    unit = (f"{'':>4} {'[dB]':>4} {'[dB]':>6} {'BER':>8}  {'':<28} {'[dB]':>6} "
            f"{'[dB]':>5}  {'':>5} {'':>6} {'rej/acc':>6}")
    for rate in S.RATES:
        clean = load_wav(OUT / f"bpsk_{rate}.wav")
        print(header)
        print(unit)
        for snr in snrs_db:
            t0 = time.perf_counter()
            y, info = simulate_channel(clean, snr, ppm=ppm, rng=rng)
            r = receive(y, rate)

            k_true = true_packet_numbers(r.packet_starts, info, rate, n_pk)
            real = k_true >= 0
            false_acc = int((~real).sum())                     # accepted, but no packet there
            rejected_true = true_packet_numbers(r.false_starts, info, rate, n_pk) >= 0
            false_rej = int((~rejected_true).sum())            # correctly rejected noise peaks
            # absolute offset of the receiver's numbering = most common
            # (true number - receiver number); 0 unless packet 0 was missed
            offset = 0
            if real.any():
                vals, counts = np.unique(k_true[real] - r.packet_index[real], return_counts=True)
                offset = int(vals[counts.argmax()])
            correct = real & (r.packet_index + offset == k_true)
            idx_err = int((real & ~correct).sum())

            err = int(np.sum(r.packet_bits[correct] != ref[k_true[correct]]))
            n = int(correct.sum()) * S.DATA_BITS
            missed = n_pk - int(correct.sum())
            ebn0 = ebn0_db(snr, rate)
            impl = implied_ebn0_db(err / n) if n and err else np.nan
            loss = f"{ebn0 - impl:5.1f}" if np.isfinite(impl) else f"{'-':>5}"
            impl_s = f"{impl:6.1f}" if np.isfinite(impl) else f"{'-':>6}"
            est = f"{r.clock_ppm:+.0f}" if np.isfinite(r.clock_ppm) else "?"
            print(f"{rate:>4} {snr:>4} {ebn0:>6.1f} {theoretical_ber(snr, rate):>8.1e}  "
                  f"{format_ber(err, n):<28} {impl_s} {loss}  "
                  f"{int(correct.sum()):>2}/{n_pk:<2} {missed:>6} {false_rej:>3}/{false_acc:<2} "
                  f"{idx_err:>7} {est + '/' + f'{info.ppm:+.0f}':>13} "
                  f"{time.perf_counter() - t0:>4.1f}")
        print()


# ---------------------------------------------------------------------------
# test c
# ---------------------------------------------------------------------------
def parse_recording_name(name: str):
    """'quiet_0.5m_100_hi_take1.wav' -> dict(place, distance_m, rate, hi, take), or None.

    "_hi" and "_take<n>" are optional; without "_take<n>" the take is 1.
    """
    m = RECORDING_NAME.match(name)
    if not m:
        return None
    return {"place": m["place"], "distance_m": float(m["distance"]),
            "rate": int(m["rate"]), "hi": m["hi"] is not None,
            "take": int(m["take"]) if m["take"] else 1}


def test_c() -> None:
    print("=" * 78)
    print("TEST C: real recordings in recordings/")
    print("=" * 78)
    print(f"Expected file name: {NAME_PATTERN}, e.g. quiet_0.5m_100_take1.wav")
    print("Without _hi: a playback of bpsk_<rate>.wav, compared with test_bits.txt.")
    print("With _hi:    a playback of hi.wav, compared with its 50 bits + text check.\n")
    files = sorted(p for p in RECORDINGS.iterdir() if p.is_file()) \
        if RECORDINGS.exists() else []
    if not files:
        print("No files in recordings/, skipping.")
        return
    for f in files:
        info = parse_recording_name(f.name)
        if info is None:
            print(f"SKIP {f.name}: name does not match {NAME_PATTERN}")
            continue
        if info["rate"] not in S.RATES:
            print(f"SKIP {f.name}: rate {info['rate']} is not one of {S.RATES}")
            continue
        ref = expected_hi_packets() if info["hi"] else expected_packets()
        r = receive(load_wav(f), info["rate"])
        print(f"{f.name}: place={info['place']}, distance={info['distance_m']:g} m, "
              f"rate={info['rate']}, content={'hi.wav' if info['hi'] else 'bpsk_' + str(info['rate']) + '.wav'}, "
              f"take={info['take']}")
        if len(r.packet_index) == 0:
            print("    no packets found")
            continue
        # The receiver numbers packets from the first one it found. If packet 0
        # was missed, the true numbers are larger by some offset. Possible
        # offsets: 0 .. (N - 1 - highest index). We pick the one with the
        # fewest bit errors and say so. (The test bits repeat every 20 packets,
        # so offsets 20 apart give the same errors; we take the smallest.)
        offsets = range(0, max(1, len(ref) - int(r.packet_index.max())))
        scores = [compare_packets(r, ref, o) for o in offsets]
        best = int(np.argmin([sc[0] for sc in scores]))
        err, n, missed, outside = scores[best]
        note = ("" if len(offsets) == 1 else
                f" (first packet not certain: offset chosen as {best} of 0..{len(offsets) - 1}"
                f" by fewest bit errors)")
        extra = f", {outside} extra packet(s) beyond the reference" if outside else ""
        ppm = f"{r.clock_ppm:+.1f} ppm" if np.isfinite(r.clock_ppm) else "n/a (1 packet)"
        print(f"    packets ok {len(r.packet_index) - outside}/{len(ref)}, missed {len(missed)}"
              f"{' ' + str(missed) if 0 < len(missed) <= 10 else ''}{extra}, "
              f"false detections {len(r.false_starts)}, clock offset {ppm}{note}")
        print(f"    {err} bit errors, {format_ber(err, n)}, "
              f"known-bit errors {int(r.known_errors.sum())}, text={r.text!r}")
        if info["hi"]:
            print(f"    decoded text is 'Hi': {'YES' if r.text == 'Hi' else 'NO'}")


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "ab"
    if "a" in which:
        test_a()
    if "b" in which:
        test_b()
    if "c" in which:
        test_c()
