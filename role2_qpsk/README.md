# Role 2 · QPSK simulation

[Results and figures for the final report](REPORT.md)

This experiment compares coherent QPSK with BPSK at equal energy per bit in additive white Gaussian noise (AWGN). The simulation uses rectangular pulses, ideal timing and zero carrier phase error. It imports the sample rate, carrier frequency, amplitude and random seed from [the shared settings](../role3_transmitter/settings.py).

## Reproduce the results

Run these commands from the repository root. On Windows, replace `python3` with `py`.

```bash
python3 -m pip install -r role2_qpsk/requirements.txt
python3 role2_qpsk/test_qpsk.py
python3 role2_qpsk/verify_results.py
python3 role2_qpsk/run.py --plots-only
```

The tests check bit order, carrier orthogonality, energy, noise and detection. The verification script checks the saved data. The last command redraws the figures from the CSV files without running the simulation again.

| Command | Effect |
| --- | --- |
| `python3 role2_qpsk/run.py --quick` | Checks the full workflow with 10,000 bits per point in a separate `quick/` folder. |
| `python3 role2_qpsk/run.py` | Runs 48 million bits per modulation and replaces the data and figures in `output/`. Allow several minutes. |
| `python3 role2_qpsk/run.py --help` | Lists options for a different seed, symbol rate or output directory. |

The saved run used Python 3.12.16, NumPy 2.3.5, SciPy 1.17.0 and Matplotlib 3.10.8.

## Signal model

At 48 kHz sampling and 100 symbols/s, each symbol contains 480 samples and 20 complete cycles of the 2 kHz carrier. The first bit sets the sign of the cosine template and the second sets the sign of the sine template. Bit 1 gives a positive sign and bit 0 gives a negative sign. The receiver correlates each symbol with both templates and divides each result by the energy of its template.

| Bits (I, Q) | Ideal I | Ideal Q |
| --- | ---: | ---: |
| 00 | −1 | −1 |
| 01 | −1 | +1 |
| 10 | +1 | −1 |
| 11 | +1 | +1 |

Each template has energy $E_b = A^2 N_s/2 = 153.6$ in sample-sum units, with amplitude $A=0.8$ and $N_s=480$ samples. The templates are orthogonal, so their energies add. A QPSK symbol has energy $2E_b = 307.2$ and carries two bits. At the same symbol rate, this choice doubles the average power and the raw bit rate relative to BPSK.

For a linear ratio $\gamma=E_b/N_0$, the real noise variance per sample is $E_b/(2\gamma)$. After normalization, the noise variance on each decision axis is $1/(2\gamma)$. Each sign decision therefore has the same error probability as coherent BPSK.

$$
P_b = Q(\sqrt{2\gamma}) = \tfrac{1}{2}\operatorname{erfc}(\sqrt{\gamma}).
$$

## Simulation and verification

The simulator processes 10,000 bits at a time. At each level it sends the same random bits through the two modems with independent noise streams. It adds noise to the waveform before correlation. QPSK BER counts the errors on both axes and divides by the total number of bits.

| Eb/N0 | Bits per modulation at each level |
| --- | ---: |
| 0 through 8 dB, in 1 dB steps | 1,000,000 |
| 9 dB | 3,000,000 |
| 9.6 dB | 10,000,000 |
| 10 dB | 26,000,000 |

The larger sample sizes at high Eb/N0 give roughly 100 expected bit errors per scheme at each of the last three levels. The scatter plots use separate data with common transmitted pairs and common standard-normal draws across noise levels.

- [BER data](output/ber.csv) include error counts, bit and symbol totals, theoretical probabilities and pointwise 95% Clopper–Pearson intervals.
- [I/Q samples](output/iq_samples.csv) contain the transmitted pair and received coordinates for each plotted symbol.
- Individual constellations are available at [10 dB](output/qpsk_10dB.png), [4 dB](output/qpsk_4dB.png) and [0 dB](output/qpsk_0dB.png).

The verification script independently computes the reference BER from the normal CDF. At each level it runs two exact binomial tests against theory and a two-sided Fisher test comparing the modems. It flags results below the Bonferroni threshold of 0.05/36. Theory lies within 23 of the 24 individual 95% intervals. At 1 dB, the BPSK interval ends at 0.056271, just below the theoretical 0.056282. None of the 36 comparisons crosses the adjusted threshold.
