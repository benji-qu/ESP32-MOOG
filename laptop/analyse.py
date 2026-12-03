#!/usr/bin/env python3
"""Tilt-and-Judge analysis: fit a psychometric curve to each participant.

Usage:   python analyse.py data/tilt_P01.csv data/tilt_P02.csv --boot 1000 --out results
Needs:   pip install numpy scipy pandas matplotlib

Model: P("right side lower") = lapse + (1 - 2*lapse) * Phi((angle - mu) / sigma)
  mu    = point of subjective equality (bias): the angle judged "right" half the time
  sigma = threshold width: smaller = more sensitive. The 75%-correct threshold is 0.6745*sigma
  lapse = rate of random button presses (keeps a few slips from flattening the curve)
"""
import argparse, os
import numpy as np
import pandas as pd
from scipy.stats import norm
from scipy.optimize import minimize
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RT_MIN, RT_MAX = 200, 5000   # ms; outside this the press is flagged as a guess or a lapse of attention


def p_right(x, mu, sigma, lam):
    return lam + (1 - 2 * lam) * norm.cdf((x - mu) / sigma)


def neg_log_lik(par, x, y):
    mu, log_s, lam = par
    p = np.clip(p_right(x, mu, np.exp(log_s), lam), 1e-9, 1 - 1e-9)
    return -np.sum(y * np.log(p) + (1 - y) * np.log(1 - p))


def fit(x, y):
    """Maximum-likelihood fit; tries several starting points and keeps the best."""
    bounds = [(-6, 6), (np.log(0.05), np.log(30)), (0.0, 0.1)]
    best = None
    for mu0 in (-1.0, 0.0, 1.0):
        for s0 in (1.0, 3.0):
            r = minimize(neg_log_lik, [mu0, np.log(s0), 0.02], args=(x, y),
                         method="L-BFGS-B", bounds=bounds)
            if best is None or r.fun < best.fun:
                best = r
    mu, log_s, lam = best.x
    return mu, float(np.exp(log_s)), lam


def bootstrap(x, y, n_boot, rng):
    out = []
    n = len(x)
    for _ in range(n_boot):
        i = rng.integers(0, n, n)
        if y[i].min() == y[i].max():
            continue
        out.append(fit(x[i], y[i]))
    return np.array(out)


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def analyse_file(path, n_boot, outdir, rng):
    """One psychometric fit per condition (touch, touch+vision) if the file has a 'condition' column."""
    df = pd.read_csv(path)
    pid = str(df["participant"].iloc[0])
    conds = list(dict.fromkeys(df["condition"])) if "condition" in df.columns else [None]
    results, fits = [], {}
    fig, ax = plt.subplots(figsize=(6.5, 4.2))
    xx = np.linspace(-12, 12, 300)
    for ci, cond in enumerate(conds):
        sub = df if cond is None else df[df["condition"] == cond]
        n_all = len(sub)
        no_resp = sub["response"].isna().sum()
        d = sub.dropna(subset=["response"]).copy()
        flagged = ((d["rt_ms"] < RT_MIN) | (d["rt_ms"] > RT_MAX)).sum()
        d = d[(d["rt_ms"] >= RT_MIN) & (d["rt_ms"] <= RT_MAX)]
        x = d["measured_deg"].to_numpy(float)
        y = (d["response"] == "R").to_numpy(float)
        mu, sigma, lam = fit(x, y)
        bs = bootstrap(x, y, n_boot, rng)
        lo, hi = np.percentile(bs, [2.5, 97.5], axis=0)
        err = (sub["measured_deg"] - sub["commanded_deg"]).abs()
        results.append(dict(participant=pid, condition=cond or "all", trials=n_all, no_response=int(no_resp),
                            flagged_rt=int(flagged), used=len(d), mu_deg=mu, mu_lo=lo[0], mu_hi=hi[0],
                            sigma_deg=sigma, sigma_lo=lo[1], sigma_hi=hi[1],
                            threshold75_deg=0.6745 * sigma, lapse=lam,
                            median_rt_ms=d["rt_ms"].median(), servo_error_median_deg=err.median(),
                            servo_error_max_deg=err.max()))
        fits[cond or "all"] = (mu, sigma, lam)
        col = "C%d" % ci
        g = d.groupby("commanded_deg")
        xs, ks, ns = [], [], []
        for _, grp in g:
            xs.append(grp["measured_deg"].mean())
            ks.append((grp["response"] == "R").sum())
            ns.append(len(grp))
        xs, ks, ns = np.array(xs), np.array(ks), np.array(ns)
        ps = ks / ns
        lo_w, hi_w = wilson(ks, ns)
        label = cond or "data"
        ax.errorbar(xs, ps, yerr=[ps - lo_w, hi_w - ps], fmt="o", color=col, capsize=3, label="%s (95%% CI)" % label)
        ax.plot(xx, p_right(xx, mu, sigma, lam), color=col, label="%s fit, sigma %.2f" % (label, sigma))
        ax.axvline(mu, color=col, ls=":", lw=0.8)
    ax.axhline(0.5, color="0.7", lw=0.8)
    ax.set_xlabel("platform tilt (degrees, positive = right side lower)")
    ax.set_ylabel("proportion 'right side lower'")
    ax.set_title(pid)
    ax.legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    os.makedirs(outdir, exist_ok=True)
    fig.savefig(os.path.join(outdir, "psychometric_%s.png" % pid), dpi=200)
    plt.close(fig)
    if len(results) == 2:
        r0, r1 = results
        print("%s: sigma %s %.2f deg vs %s %.2f deg (ratio %.2f; below 1 means the second is more precise)" % (
            pid, r0["condition"], r0["sigma_deg"], r1["condition"], r1["sigma_deg"], r1["sigma_deg"] / r0["sigma_deg"]))
    return results, fits


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--out", default="results")
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    rows, curves = [], []
    for p in a.files:
        res, fits = analyse_file(p, a.boot, a.out, rng)
        rows.extend(res)
        for cond, c in fits.items():
            curves.append(("%s %s" % (res[0]["participant"], cond), c))
    table = pd.DataFrame(rows)
    os.makedirs(a.out, exist_ok=True)
    table.to_csv(os.path.join(a.out, "summary.csv"), index=False)
    pd.set_option("display.width", 200)
    print(table.round(2).to_string(index=False))
    if len(curves) > 1:
        fig, ax = plt.subplots(figsize=(6, 4))
        xx = np.linspace(-10, 10, 300)
        for pid, (mu, s, lam) in curves:
            ax.plot(xx, p_right(xx, mu, s, lam), label=pid)
        ax.axhline(0.5, color="0.7", lw=0.8)
        ax.set_xlabel("platform tilt (degrees)")
        ax.set_ylabel("proportion 'right side lower'")
        ax.legend()
        fig.tight_layout()
        fig.savefig(os.path.join(a.out, "all_participants.png"), dpi=200)
        for cond, sub in table.groupby("condition"):
            if len(sub) > 1:
                print("\nGroup (%s): bias mean %.2f deg (SE %.2f); sigma mean %.2f deg (SE %.2f); n = %d" % (
                    cond, sub.mu_deg.mean(), sub.mu_deg.std(ddof=1) / np.sqrt(len(sub)),
                    sub.sigma_deg.mean(), sub.sigma_deg.std(ddof=1) / np.sqrt(len(sub)), len(sub)))


if __name__ == "__main__":
    main()
