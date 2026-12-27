# Role 1 · BPSK simulation and theoretical BER

[Results and report section](REPORT.md)

This simulation checks coherent BPSK over an additive white Gaussian noise (AWGN) channel against the theoretical bit error probability. It uses rectangular pulses, ideal timing, and zero carrier phase error, importing the shared parameters (`FS`, `FC`, `RATES`, `AMPLITUDE`, `SEED`) from [`../role3_transmitter/settings.py`](../role3_transmitter/settings.py).

## Files

| File | Description |
| --- | --- |
| `bpsk.py` | Main script: defines `channel(signal, noise, delay=0, rng=None)`, runs the Monte Carlo sweep in 10,000-bit blocks, verifies theory via `scipy.special.ndtr`, and generates the CSV and plot. |
| `REPORT.md` | Summary text, real-link comparison, and AI usage note for the final report. |
| `output/role1_bpsk_ber.csv` | Saved simulation table (0–10 dB, error counts, BER, 95% Clopper–Pearson intervals, and exact binomial p-values). |
| `output/role1_bpsk_ber.png` | Logarithmic BER curve (simulation vs. theory) with a `BER / theory` residual panel. |

## Setup (Windows CMD)

1. Open the repository root folder (`signals-systems-project-22-main`) in File Explorer, type `cmd` in the address bar, and press **Enter**. *(Alternatively, in an already open CMD window:)*

   ```cmd
   cd /d "path\to\signals-systems-project-22-main"
   ```
2. Check that Python 3 is installed:

   ```cmd
   python --version
   ```
3. Install the required packages (`numpy`, `scipy`, `matplotlib`):

   ```cmd
   python -m pip install numpy scipy matplotlib
   ```

*(On macOS or Linux, replace `python` with `python3`.)*

## Running

Always run from the **repository root** so `bpsk.py` can import `role3_transmitter/settings.py`.

| Command | Effect |
| --- | --- |
| `python role1_bpsk\bpsk.py` | Runs the default 0–10 dB sweep (3.4 million bits total), saves `output\role1_bpsk_ber.csv` and `output\role1_bpsk_ber.png`. |
| `python role1_bpsk\bpsk.py --plots-only` | Redraws `output\role1_bpsk_ber.png` from the saved CSV without re-running the simulation. |
| `python role1_bpsk\bpsk.py --quick` | Fast smoke test with 10,000 bits per $E_b/N_0$ level. |
| `python role1_bpsk\bpsk.py --role2-plan` | Heavier sweep matching Role 2's sample counts across integer 0–10 dB. |
| `python role1_bpsk\bpsk.py --help` | Lists all options (`--rate`, `--seed`, `--out`). |

