# Role 5 · Phase error and correction

Place this folder next to role3_transmitter and role4_receiver. From the project root, with Python, NumPy, SciPy and Matplotlib installed, run

```sh
python -m role5_phase.test_phase
python -m role5_phase.analysis
```

The first command tests synthetic pilots, three transmitter files and the recorded greeting. The second regenerates both figures and the CSV using seed 42. The work plan leaves the noise level open. We chose 6 dB to keep low-angle errors measurable.

## Receiver handoff

```python
from role5_phase.phase import estimate_phase
phase_radians = estimate_phase(known_part, known_bits)
```

Supply aligned real samples of the pilot only, flat or shaped (8, samples_per_symbol). A batch of shape (packets, 8, samples_per_symbol) returns one angle per packet. The defaults come from Role 3.

Role 4 already defines an equivalent estimator locally. The test swaps in this implementation only while running, so the normal decoder remains unchanged. To use this version permanently, coordinate with Role 4 to replace their local definition with the import above and run the receiver as a module from the repository root.

See REPORT.md for the group report, output/tests.txt for the test results and output/ber.csv for exact counts.
