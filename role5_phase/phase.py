"""Packet phase in radians for the Project 22 BPSK receiver."""
import numpy as np
from role3_transmitter.settings import KNOWN_BITS, FC, FS


def estimate_phase(known_part, known_bits=KNOWN_BITS, fc=FC, fs=FS):
    """Accept a flat pilot or (..., bits, samples per bit) aligned samples."""
    x = np.asarray(known_part, dtype=float)
    bits = np.asarray(known_bits)
    if bits.ndim != 1 or not bits.size or not np.isin(bits, [0, 1]).all():
        raise ValueError("Expected a nonempty sequence of binary pilot bits")
    if x.ndim == 1:
        x = x.reshape(bits.size, -1)
    if x.ndim < 2 or x.shape[-2] != bits.size or not x.shape[-1]:
        raise ValueError("Supply one complete segment per known bit")
    # Each supported symbol spans whole carrier cycles. Undo BPSK polarity
    # before projecting onto cos - j sin, giving C - jS.
    aligned = np.einsum('...kn,k->...n', x, 2.0 * bits - 1)
    ref = np.exp(-2j * np.pi * fc * np.arange(x.shape[-1]) / fs)
    z = aligned @ ref
    return np.arctan2(z.imag, z.real)
