# quick_summary.py - Stage 2 summary: percent "RIGHT" and percent correct at each tilt angle.
# Usage: python quick_summary.py tilt_P01.csv
import sys
import pandas as pd

d = pd.read_csv(sys.argv[1])
n_all = len(d)
d = d[d["response"].isin(["L", "R"])]
print("%d of %d trials have a response" % (len(d), n_all))
d["right"] = (d["response"] == "R").astype(int)
d["correct"] = (d["right"] == (d["commanded_deg"] > 0)).astype(int)
def table(sub):
    return sub.groupby("commanded_deg").agg(trials=("right", "size"),
                                            pct_right=("right", "mean"),
                                            pct_correct=("correct", "mean"),
                                            mean_measured_deg=("measured_deg", "mean"),
                                            median_rt_ms=("rt_ms", "median")).round(2)

if "condition" in d.columns:                      # trial.py with conditions: one table per condition
    for cond, sub in d.groupby("condition"):
        print("\n=== condition: %s ===" % cond)
        print(table(sub))
        print("percent correct: %.0f%%" % (100 * sub["correct"].mean()))
else:
    print(table(d))
print("\noverall percent correct: %.0f%%" % (100 * d["correct"].mean()))
print("worst |measured - commanded|: %.2f deg" % (d["measured_deg"] - d["commanded_deg"]).abs().max())
