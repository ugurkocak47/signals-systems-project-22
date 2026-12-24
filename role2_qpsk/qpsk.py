"""Coherent passband BPSK and QPSK, with rectangular symbol pulses.

The rows of the carrier matrix are A*cos and (for QPSK) A*sin.
One row of a waveform is one full symbol interval. No WAV clipping,
packet timing uncertainty, carrier offset or phase error is introduced.
"""
from pathlib import Path
import sys

import numpy as np
from scipy.special import erfc

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from role3_transmitter import settings as S


def carriers(rate=100):
    """Return two orthogonal templates with shape (2, samples_per_symbol)."""
    if rate not in S.RATES or S.FS % rate or S.FC % rate:
        raise ValueError(f"Use one of {S.RATES} with whole samples and cycles per symbol")
    t = np.arange(S.FS // int(rate)) / S.FS
    phase = 2 * np.pi * S.FC * t
    refs = S.AMPLITUDE * np.stack((np.cos(phase), np.sin(phase)))
    eb = refs[0] @ refs[0]
    if eb <= 0 or not np.allclose(refs @ refs.T, eb * np.eye(2), atol=1e-10):
        raise ValueError("The two carrier templates must be orthogonal with equal energy")
    return refs


def modulate(bits, refs):
    """Map consecutive bits to signed carriers. Use refs[:1] for BPSK."""
    bits = np.asarray(bits)
    width = len(refs)
    if width not in (1, 2) or bits.ndim != 1 or not bits.size or bits.size % width:
        raise ValueError("Supply a nonempty flat array of whole symbols (pairs for QPSK)")
    if not np.all((bits == 0) | (bits == 1)):
        raise ValueError("Bits must be 0 or 1")
    # Convert before subtracting, so uint8 zero becomes -1, never 255.
    signs = 2 * bits.astype(refs.dtype).reshape(-1, width) - 1
    return signs @ refs


def correlate(received, refs):
    """Integrate against each template and normalize clean coordinates to +/-1."""
    received = np.asarray(received)
    if received.ndim != 2 or received.shape[1] != refs.shape[1]:
        raise ValueError("Expected one complete symbol per row")
    energies = np.sum(refs ** 2, axis=1)
    return (received @ refs.T) / energies


def decide(coordinates):
    """Return a flat bit stream. For QPSK the order is I0, Q0, I1, Q1, ..."""
    return (np.asarray(coordinates) > 0).astype(np.uint8).ravel()


def noise_std(ebn0_db, eb):
    """Real AWGN has variance N0/2 per sample, with Eb in sample-sum units."""
    gamma = 10.0 ** (ebn0_db / 10.0)
    return np.sqrt(eb / (2 * gamma))


def theory(ebn0_db):
    """Coherent BPSK and Gray-coded QPSK bit error probability in AWGN."""
    gamma = 10.0 ** (np.asarray(ebn0_db) / 10.0)
    return 0.5 * erfc(np.sqrt(gamma))


def transmit(bits, refs, sigma, rng):
    """Modulate, add independent noise at every sample, then correlate."""
    x = modulate(bits, refs)
    noise = rng.standard_normal(x.shape, dtype=x.dtype)
    noise *= sigma
    noise += x
    return correlate(noise, refs)
