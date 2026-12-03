# plot_shift.py - draw the angle-versus-time curves recorded by shift_test.py.
# Usage:  python3 plot_shift.py shift_log.jsonl      (writes shift_plot.png and opens nothing)
import sys, json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

path = sys.argv[1] if len(sys.argv) > 1 else "shift_log.jsonl"
rows = [json.loads(l) for l in open(path) if l.strip()]
modes = sorted({r["mode"] for r in rows})
targets = sorted({r["target"] for r in rows})
fig, axs = plt.subplots(len(modes), len(targets), figsize=(4.2 * len(targets), 3.2 * len(modes)),
                        sharex=True, squeeze=False)
for i, m in enumerate(modes):
    for j, tg in enumerate(targets):
        ax = axs[i][j]
        for r in [x for x in rows if x["mode"] == m and x["target"] == tg]:
            ax.plot([t / 1000 for t in r["t"]], r["a"], lw=1, alpha=0.8)
        ax.axhline(tg, color="k", ls="--", lw=0.8)
        ax.set_title("%s, target %+d deg" % (m, tg), fontsize=10)
        if j == 0: ax.set_ylabel("angle (deg)")
        if i == len(modes) - 1: ax.set_xlabel("time (s)")
fig.suptitle("Platform angle during each move (dashed = target)")
fig.tight_layout()
out = path.rsplit(".", 1)[0] + "_plot.png"
fig.savefig(out, dpi=130)
print("saved", out)
