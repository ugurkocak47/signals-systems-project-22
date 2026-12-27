# Role 5 · Carrier phase error and correction

At a fixed $E_b/N_0$ of 6 dB, we simulated one million bits per modulation at each of five receiver phase offsets. At 45°, QPSK had a 24.99% bit error rate because one coordinate of each ideal symbol fell on a decision boundary, while BPSK retained a positive decision margin and had a 2.29% error rate. At 90°, both schemes reached approximately 50% BER. Using the eight known bits to estimate each packet’s phase recovered a 60° test shift at all three symbol rates and allowed the receiver to decode “Hi” from the quiet-room recording at 0.5 m.

![I and Q at five receiver offsets](output/constellations.png)

Each panel shows 1,800 noisy symbols before correction. Dark lines mark decision boundaries. BPSK uses only the sign of I, while QPSK uses both signs.

![Theoretical curves and simulated points](output/ber.png)

## Method

We used normalized matched-filter outputs with independent Gaussian noise of variance $1/(2\gamma)$ per axis, where $\gamma=10^{6/10}$. The positive sine convention for Q gives a counterclockwise rotation when the receiver reference advances. With $a=\sqrt{2\gamma}$, the BPSK error probability is $Q(a\cos\theta)$. For QPSK the two possible decision margins give the average of $Q(a(\cos\theta+\sin\theta))$ and $Q(a(\cos\theta-\sin\theta))$, where $Q$ denotes the standard Gaussian upper tail.

For each packet we multiply the eight pilot segments by the signs of 10110010 to undo the transmitted polarity. Correlation with cosine and sine gives C and S. A received cosine with phase φ has sine coefficient −sin φ, so the estimate is atan2(−S, C) in radians. The receiver adds this estimate to its cosine reference for the data symbols. This assumes accurate symbol timing and little drift within a packet.

## Verification

The Role 4 receiver using the Role 5 estimator recovered all 3,000 bits in each original transmitter WAV at 50, 100 and 200 symbols/s. These files bypass the acoustic channel. The separate recorded “Hi” check at 100 symbols/s establishes short-message recovery only.

## AI use

OpenAI ChatGPT (Codex) reviewed the repository, wrote the Role 5 implementation and tests, ran the simulations and receiver checks, generated the figures and drafted this section.
