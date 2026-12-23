"""
Fake acoustic channel for testing the receiver without a speaker and phone.

It applies, in this order, what happens between the laptop and the phone:
  1. a random carrier phase shift (speaker/mic phase response, air path);
  2. a sample-rate (clock) offset, e.g. 50 ppm: the phone samples slightly
     faster or slower than the laptop plays;
  3. a random delay (the phone starts recording at an unknown time);
  4. additive white Gaussian noise at a chosen SNR.

SNR definition: signal power *while transmitting* (A^2/2 for a BPSK tone of
amplitude A) divided by the noise power per sample, over the full 0..FS/2 band.
For BPSK the quantity that sets the bit error rate is Eb/N0:

    Eb = A^2 * Ns / 2      (energy of one symbol of Ns samples)
    N0 = 2 * sigma^2       (real white noise of variance sigma^2)
    Eb/N0 = SNR * Ns / 2   ->  slower rates get more energy per bit

and theory says  BER = 0.5 * erfc(sqrt(Eb/N0)).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.signal import hilbert, resample
from scipy.special import erfc

from receiver import S


@dataclass
class ChannelInfo:
    phase: float       # applied carrier phase shift [rad]
    ppm: float         # applied clock offset [parts per million]
    delay: int         # samples of silence added in front
    sigma: float       # noise standard deviation
    snr_db: float


def simulate_channel(x, snr_db, ppm=50.0, max_delay_s=0.5, rng=None):
    """Pass clean samples x (float, at S.FS) through the fake channel.

    Returns (y, ChannelInfo). The sign of the clock offset and the phase and
    delay are random; |ppm| is fixed so results are comparable.
    """
    rng = np.random.default_rng(rng)
    x = np.asarray(x, dtype=np.float64)

    # 1. Phase shift: rotate the analytic signal. This shifts every frequency
    #    component (chirp and carrier) by the same angle, like a channel with a
    #    flat amplitude response and a constant phase offset.
    phase = rng.uniform(-np.pi, np.pi)
    x = np.real(hilbert(x) * np.exp(1j * phase))

    # 2. Clock offset: if the phone samples at FS*(1+eps), the same sound
    #    gives len*(1+eps) samples. FFT resampling is exact for this
    #    band-limited signal (the file starts and ends with silence).
    ppm = float(ppm) * rng.choice([-1.0, 1.0])
    n_out = int(round(len(x) * (1 + ppm * 1e-6)))
    x = resample(x, n_out)

    # 3. Random delay.
    delay = int(rng.integers(0, int(max_delay_s * S.FS) + 1))
    x = np.concatenate([np.zeros(delay), x])

    # 4. White Gaussian noise everywhere, including the silent parts.
    signal_power = S.AMPLITUDE ** 2 / 2
    sigma = np.sqrt(signal_power / 10 ** (snr_db / 10))
    y = x + rng.normal(0.0, sigma, len(x))
    return y, ChannelInfo(phase, ppm, delay, sigma, snr_db)


def ebn0_db(snr_db, rate):
    """Eb/N0 in dB for a given per-sample SNR and symbol rate."""
    return snr_db + 10 * np.log10((S.FS // rate) / 2)


def theoretical_ber(snr_db, rate):
    """Coherent BPSK in white noise: 0.5 * erfc(sqrt(Eb/N0))."""
    return 0.5 * erfc(np.sqrt(10 ** (ebn0_db(snr_db, rate) / 10)))
