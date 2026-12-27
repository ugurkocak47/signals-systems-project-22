"""Normalized matched-filter simulation with the team's +sin Q convention."""
import csv
from pathlib import Path
import numpy as np
from scipy.special import ndtr
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

OUT = Path(__file__).resolve().parent/'output'
ANGLES = [0, 15, 30, 45, 90]
DB = 6
N = 1_000_000
SCALE = np.sqrt(2*10**(DB/10))
COLORS = ['#12629b', '#bd471e']


def theory(degrees, qpsk):
    a = np.deg2rad(degrees)
    c, s = SCALE*np.cos(a), SCALE*np.sin(a)
    return (ndtr(-c-s)+ndtr(-c+s))/2 if qpsk else ndtr(-c)


def main():
    OUT.mkdir(exist_ok=True)
    rng = np.random.default_rng(42)
    plt.rcParams.update({'axes.spines.top': False, 'axes.spines.right': False,
                         'text.color': '#162d45', 'axes.labelcolor': '#162d45'})
    fig, axes = plt.subplots(2, 5, figsize=(14, 6), layout='constrained')
    chart, ax = plt.subplots(figsize=(8, 4.8), layout='constrained')
    rows = []
    for k, name in enumerate(['BPSK', 'QPSK']):
        # Unit signed amplitude per bit. Reuse noise across the five rotations.
        bits = rng.integers(2, size=(N//(1+k), 1+k))
        signs = 2*bits-1
        x = signs[:, 0] + 1j*(signs[:, 1] if k else 0)
        x += (rng.normal(size=x.size)+1j*rng.normal(size=x.size))/SCALE
        rates = []
        for j, deg in enumerate(ANGLES):
            # Receiver references cos(wt+a), sin(wt+a) rotate I+jQ by +a.
            y = x*np.exp(1j*np.deg2rad(deg))
            errors = np.count_nonzero((y.real > 0) != bits[:, 0])
            if k:
                errors += np.count_nonzero((y.imag > 0) != bits[:, 1])
            rates.append(errors/N)
            rows.append([name, deg, DB, N, errors, errors/N, theory(deg, k)])
            p = axes[k, j]
            p.scatter(y.real[:1800], y.imag[:1800], s=3, alpha=.32,
                      color=COLORS[k], linewidths=0)
            p.axvline(0, color='#34495e', lw=1)
            p.axhline(0, color='#34495e' if k else '#c6d0dc', lw=1)
            p.set(xlim=(-2.7, 2.7), ylim=(-2.7, 2.7), aspect='equal',
                  xticks=[-2,0,2], yticks=[-2,0,2], xlabel=f'I    |    BER {errors/N:.4f}')
            if j == 0:
                p.set_ylabel(name+'   /   Q', weight='bold')
            if not k:
                p.set_title(f'{deg}°', weight='bold')
        grid = np.linspace(0, 90, 361)
        ax.plot(grid, theory(grid,k), color=COLORS[k], label=name+' theory')
        ax.scatter(ANGLES, rates, marker=['o','s'][k], s=52, facecolors='none',
                   edgecolors=COLORS[k], label=name+' simulation', clip_on=False)
    ax.set(xlabel='Receiver phase error (degrees)', ylabel='Bit error rate',
           xticks=np.arange(0,91,15), xlim=(-2,92), ylim=(.001,.7), yscale='log')
    ax.grid(alpha=.22)
    ax.legend(frameon=False)
    ax.set_title('Bit errors at equal energy per bit  •  Eb/N₀ = 6 dB', loc='left', pad=12)
    fig.suptitle('Received constellations at 6 dB   /   Normalized I and Q', weight='bold')
    fig.savefig(OUT/'constellations.png', dpi=170)
    chart.savefig(OUT/'ber.png', dpi=180)
    with (OUT/'ber.csv').open('w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['scheme','degrees','EbN0_dB','bits','errors','BER','theory'])
        writer.writerows(rows)


if __name__ == '__main__':
    main()
