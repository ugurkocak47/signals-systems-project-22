"""Rebuild the publication figures from the two Role 2 CSV files."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np

if __package__:
    from .qpsk import theory
else:
    from qpsk import theory

INK, GRAY, GRID = '#142C42', '#435D71', '#DEE7EC'
BLUE, TEAL, ORANGE, PURPLE = '#1865B6', '#008071', '#C34C1E', '#8845A9'
PALETTE = (BLUE, PURPLE, ORANGE, TEAL)
NAMES = ('Low noise', 'Medium noise', 'High noise')
STYLE = {'font.family': 'DejaVu Sans', 'font.size': 10.5, 'text.color': INK,
         'axes.labelcolor': INK, 'axes.titlecolor': INK, 'axes.edgecolor': GRID,
         'xtick.color': GRAY, 'ytick.color': GRAY, 'axes.axisbelow': True,
         'grid.color': GRID, 'grid.linewidth': 0.65, 'legend.frameon': False,
         'xtick.major.size': 0, 'ytick.major.size': 0, 'savefig.dpi': 220}


def save(fig, out, name):
    fig.savefig(out / (name + '.png'), facecolor='white')
    plt.close(fig)


def panel(ax, sample, db, title, limit, show_y):
    i, q = sample['i'], sample['q']
    labels = 2 * sample['bit_i'] + sample['bit_q']
    errors = (np.count_nonzero((i > 0) != sample['bit_i']) +
              np.count_nonzero((q > 0) != sample['bit_q']))
    ax.set(xlim=(-limit, limit), ylim=(-limit, limit), aspect='equal',
           xticks=range(-3, 4), yticks=range(-3, 4), xlabel='In-phase I (normalized)')
    if show_y:
        ax.set_ylabel('Quadrature Q (normalized)')
    ax.grid()
    ax.axhline(0, color=GRAY, lw=1, ls='--')
    ax.axvline(0, color=GRAY, lw=1, ls='--')
    # Color by the SENT pair so points crossing a boundary remain visible.
    ax.scatter(i, q, c=np.array(PALETTE)[labels.astype(int)], s=7, alpha=0.48, lw=0)
    ax.scatter([-1, -1, 1, 1], [-1, 1, -1, 1], s=85, c=INK, marker='X',
               edgecolors='white', lw=1.15, zorder=4)
    ax.set_title(title + rf'   $E_b/N_0$ = {db} dB', fontsize=13, fontweight='bold', pad=12)
    ax.text(0.5, -0.20, f'{errors:,} bit errors in {2 * len(i):,} displayed bits',
            transform=ax.transAxes, color=GRAY, ha='center', fontsize=10.5)


def constellation_legend(fig):
    handles = [Line2D([], [], color=c, marker='o', ls='', markersize=7,
                      label=f'{j:02b}') for j, c in enumerate(PALETTE)]
    handles.append(Line2D([], [], color=INK, marker='X', ls='', markersize=8,
                          label='Ideal'))
    fig.legend(handles=handles, ncol=5, loc='lower center', bbox_to_anchor=(0.5, 0.015),
               title='Transmitted bits (I, Q)', handletextpad=0.22, columnspacing=1.3)


def constellations(out, data, levels):
    limit = max(3.75, np.ceil(4 * max(abs(data['i']).max(), abs(data['q']).max()) + 0.1) / 4)
    group, axes = plt.subplots(1, 3, figsize=(14.5, 6.25))
    group.subplots_adjust(left=0.055, right=0.99, bottom=0.295, top=0.91, wspace=0.16)
    for index, db in enumerate(levels):
        sample = data[data['ebn0_db'] == db]
        if not len(sample):
            raise ValueError(f'Missing constellation data at {db} dB')
        panel(axes[index], sample, db, NAMES[index], limit, index == 0)
        fig, ax = plt.subplots(figsize=(5.85, 7.15))
        fig.subplots_adjust(left=0.14, right=0.97, bottom=0.24, top=0.94)
        panel(ax, sample, db, NAMES[index], limit, True)
        constellation_legend(fig)
        save(fig, out, f'qpsk_{db}dB')
    constellation_legend(group)
    save(group, out, 'qpsk_constellations')


def ber_figure(out, rows):
    db, p = rows['ebn0_db'], rows['theory_ber']
    fig, (ax, residual) = plt.subplots(2, 1, figsize=(9.6, 6.9), sharex=True,
                                      gridspec_kw={'height_ratios': [3.1, 1]})
    fig.subplots_adjust(left=0.12, right=0.97, top=0.90, bottom=0.12, hspace=0.12)
    ax.set_title('Bit error rate at equal energy per bit', loc='left', pad=12,
                 fontsize=15, fontweight='bold')
    smooth = np.linspace(db.min(), db.max(), 401)
    ax.semilogy(smooth, theory(smooth), color=INK, lw=1.7, label='Coherent AWGN theory')
    ax.set(ylabel='Bit error rate (BER)', ylim=(1e-6, 0.16), xlim=(-0.28, 10.28))
    ax.minorticks_off()
    residual.axhline(1, color=INK, lw=1.05)
    residual.set(xlabel=r'$E_b/N_0$ (dB)', ylabel='BER / theory', xticks=db,
                 xticklabels=[f'{d:g}' for d in db])
    for a in (ax, residual):
        a.grid()
        a.tick_params(pad=6)
    zero = False
    for key, color, marker in [('bpsk', BLUE, 'o'), ('qpsk', ORANGE, 'x')]:
        y, lo, hi = (rows[key + '_' + col] for col in ('ber', 'low95', 'high95'))
        ok = y > 0
        style = dict(color=color, marker=marker, ms=9 if key == 'bpsk' else 6,
                     mew=1.7, mfc='none', ls='none')
        ax.plot(db[ok], y[ok], label=key.upper() + ' simulation', **style)
        if (~ok).any():
            zero = True
            ax.plot(db[~ok], hi[~ok], 'v', color=color, mfc='none', ms=7)
        residual.errorbar(db[ok], y[ok] / p[ok],
                          yerr=np.array([y[ok] - lo[ok], hi[ok] - y[ok]]) / p[ok],
                          elinewidth=1.1, capsize=2.7, **style)
    ax.legend(loc='lower left', borderaxespad=1.2, labelspacing=0.8)
    if zero:
        ax.text(0.98, 0.94, '▽  Zero errors: upper 95% limit', transform=ax.transAxes,
                ha='right', va='top', fontsize=9, color=GRAY)
    residual.text(0.02, 0.92, 'Pointwise 95% intervals', va='top',
                  transform=residual.transAxes, fontsize=9, color=GRAY)
    residual.margins(y=0.14)
    save(fig, out, 'ber_comparison')


def make_plots(out, levels):
    data = np.genfromtxt(out / 'iq_samples.csv', delimiter=',', names=True)
    rows = np.genfromtxt(out / 'ber.csv', delimiter=',', names=True, ndmin=1)
    with plt.rc_context(STYLE):
        constellations(out, data, levels)
        ber_figure(out, rows)
