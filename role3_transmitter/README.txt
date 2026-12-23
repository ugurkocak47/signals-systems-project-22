ROLE 3 - BPSK TRANSMITTER

Run: py transmitter.py
Requires numpy and scipy.

Generated files in output/:
- bpsk_50.wav, bpsk_100.wav, bpsk_200.wav: each 1000 bits repeated 3 times.
- test_bits.txt: original 1000 bits, one bit per line.
- hi.wav: UTF-8 "Hi" at 100 symbols/s, first 16 data bits; remaining 34 are zero padding.

Receiver agreement:
48 kHz mono PCM16, carrier 2 kHz, 1=+cos, 0=-cos.
Linear cosine chirp 1 to 3 kHz, 0.1 s, followed by 8 known bits 10110010,
50 data bits, 0.2 s silence. 1 s silence at start/end of each file.
Every symbol starts with phase zero; the selected rates all have integer cycles.
For BER use np.tile(np.loadtxt("test_bits.txt", dtype=int), 3).
Amplitude 0.8 and fixed RNG seed 42 are implementation choices.

Share settings.py and transmitter.py with Role 4 and the test bits with Role 6.
AI assisted with writing/testing this code.
