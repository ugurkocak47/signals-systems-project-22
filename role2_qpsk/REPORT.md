# QPSK constellations and bit error rate

We transmitted pairs of bits on a 2 kHz cosine and sine and recovered the two bits with separate correlators in additive white Gaussian noise. At 100 symbols/s, QPSK carried 200 bits/s and BPSK carried 100 bits/s, with equal energy per bit and twice the average signal power for QPSK. The four QPSK clusters were distinct at 10 dB and increasingly overlapped as $E_b/N_0$ fell to 4 dB and then 0 dB. At 4 dB, one million bits per scheme gave a bit error rate of 0.012528 for QPSK and 0.012473 for BPSK, close to the common theoretical value of 0.012501.

![Received QPSK symbols at 10, 4 and 0 dB, with the same axis limits](output/qpsk_constellations.png)

**Received QPSK constellations.** Each panel shows 4,000 symbols. Colors identify transmitted bit pairs and crosses mark ideal centers. The dashed lines are the decision boundaries. Crossing one boundary changes one bit. The three panels show 0, 94 and 640 bit errors, respectively, in 8,000 displayed bits each.

![Simulated BPSK and QPSK bit error rates against the theoretical curve](output/ber_comparison.png)

**BER at equal energy per bit.** The line gives the coherent prediction $P_b=Q(\sqrt{2E_b/N_0})$. The circles and crosses show simulated BPSK and QPSK results. The lower panel divides each BER and its pointwise 95% confidence interval by the theoretical probability. A ratio of one indicates agreement with theory.

The BER sweep used 48 million bits per modulation across 12 levels and assumed perfect timing and phase synchronization. At 10 dB the larger run detected 90 BPSK errors and 98 QPSK errors in 26 million bits per scheme. This explains why the smaller constellation sample can show zero errors even when the error probability is positive.

## AI use

OpenAI ChatGPT (Codex) wrote the Role 2 simulation and tests, ran the experiments, generated the plots, checked the results against theory and drafted this section. The team plan specified the bit mapping and equal-energy comparison. The assistant selected the plotted noise levels and sample sizes. These results describe the simulated channel. The team reports the phone measurements separately.
