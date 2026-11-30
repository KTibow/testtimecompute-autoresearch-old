"""Evenly thin a run's snapshot labels (always keeping the last) so re-scoring and tournaments stay tractable."""
import re
def order(label):
    if label in ("main_end", "w_end"):
        return 10 ** 9
    m = re.search(r"\d+", label)
    return int(m.group(0)) if m else 0
def thin(labels, n):
    labels = sorted(set(labels), key=order)
    if len(labels) <= n:
        return labels
    idx = sorted({round(i * (len(labels) - 1) / (n - 1)) for i in range(n)})
    return [labels[i] for i in idx]
