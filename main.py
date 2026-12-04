import json
import os
import sys
import statistics

CHANGES = ("sustained_rise", "step_stable", "spike_recovery")


def med(xs):
    return statistics.median(xs) if xs else 0.0


def quant(xs, q):
    if not xs:
        return 0.0
    s = sorted(xs)
    k = (len(s) - 1) * q
    f = int(k)
    c = min(f + 1, len(s) - 1)
    return s[f] + (s[c] - s[f]) * (k - f)


def mad(xs):
    if not xs:
        return 0.0
    m = med(xs)
    return med([abs(x - m) for x in xs])


def sigma_of(av, k):
    """Robust noise from successive differences of the readings before the split."""
    pre = av[:k]
    if len(pre) < 3:
        return 0.0
    diffs = [abs(pre[i + 1] - pre[i]) for i in range(len(pre) - 1)]
    return max(1.4826 * mad(diffs) / 1.4142, 1e-9)


def clean_series(ts, vs):
    """Drop the inactive floor and isolated glitches; return active times, values, noise."""
    n = len(ts)
    p90, lo = quant(vs, 0.90), min(vs)
    floor = lo + 0.05 * max(p90 - lo, 1e-9)
    act = [(ts[i], vs[i]) for i in range(n) if vs[i] > floor]
    if len(act) < 15:
        return None
    at = [a[0] for a in act]
    av = [a[1] for a in act]
    if at[-1] - at[0] < 14.0:
        return None
    diffs = [abs(av[i + 1] - av[i]) for i in range(len(av) - 1)]
    sigma = max(1.4826 * mad(diffs) / 1.4142, 1e-9)
    out_t, out_v = [], []
    for j in range(len(av)):
        keep = True
        if 0 < j < len(av) - 1:
            left, value, right = av[j - 1], av[j], av[j + 1]
            dev = abs(value - (left + right) / 2.0)
            if dev > max(4.0 * sigma, 0.4 * max(left, right)) and abs(left - right) < 0.5 * dev:
                keep = False
        if keep:
            out_t.append(at[j])
            out_v.append(av[j])
    return out_t, out_v, sigma


def rule_c_tail(at, av, sigma):
    """True when the only departure is a very short, very recent tail (the brief's rule C)."""
    m = len(av)
    head = med(av[:max(3, int(m * 0.6))])
    j = m - 1
    while j >= 0 and av[j] > head + max(4 * sigma, 0.15 * head):
        j -= 1
    tail = m - 1 - j
    if not 2 <= tail <= 5:
        return False
    pre_t = at[j] if j >= 0 else at[0]
    return at[-1] - (pre_t + at[j + 1]) / 2.0 < 7.0


def best_change_point(at, av):
    """The split the brief's confirmation spans allow, with the strongest level change."""
    m = len(av)
    best = None
    for k in range(1, m):
        if k < 6 or (at[k - 1] - at[0]) < 10.0:
            continue
        if (m - k) < 7 or (at[-1] - at[k]) < 14.0:
            continue
        pre = av[max(0, k - 8):k]
        post = av[k:k + 8]
        pm, om = med(pre), med(post)
        if pm <= 0:
            continue
        dev = om - pm
        if dev <= 0:
            continue
        noise = max(mad(pre), 0.02 * pm)
        score = dev / max(5.0 * noise, 1e-9)
        if best is None or score > best[0]:
            best = (score, k, pm, om, dev)
    return best


def onset_of(at, av, k, sigma):
    """Walk back from the split to the first reading that stays departed."""
    base_all = med(av[:k])
    thr = base_all + max(2.0 * sigma, 0.12 * base_all)
    j = k
    while j > 0 and med(av[max(0, j - 1):j + 2]) > thr:
        j -= 1
    return at[j]


def shape_of(post, pm, om, sigma, tail_m):
    """Spike, continuing rise, or a persistent step, from the readings after the split."""
    peak = max(post[:min(len(post), 20)]) if post else om
    if peak > pm + max(5 * sigma, 0.30 * pm) and tail_m <= pm + 0.35 * (peak - pm):
        return "spike_recovery"
    if len(post) >= 8:
        last_post = med(post[-4:])
        mid_post = med(post[len(post) // 2:])
        if last_post > mid_post + max(3 * sigma, 0.10 * abs(mid_post)):
            return "sustained_rise"
    return "step_stable"


def analyse(ts, vs):
    if len(ts) != len(vs) or len(ts) < 4:
        return "insufficient_data", None
    got = clean_series(ts, vs)
    if got is None:
        return "insufficient_data", None
    at, av, sigma = got
    m = len(av)
    if m < 15:
        return "insufficient_data", None
    if rule_c_tail(at, av, sigma):
        return "insufficient_data", None
    best = best_change_point(at, av)
    if best is None:
        return "no_change", None
    _, k, pm, om, dev = best
    if dev < max(0.10 * pm, 3.0 * max(mad(av[max(0, k - 10):k]), 1e-9)):
        return "no_change", None
    onset = onset_of(at, av, k, sigma_of(av, k))
    post = av[k:]
    tail_m = med(av[-min(6, m):])
    return shape_of(post, pm, om, sigma, tail_m), onset


def process(path, outdir):
    with open(path, encoding="utf-8") as f:
        data = json.loads(f.readline())
    label, onset = analyse(data["timestamps"], data["values"])
    stem = os.path.splitext(os.path.basename(path))[0]
    answer = {"label": label, "onset_time": onset if label in CHANGES else None}
    os.makedirs(outdir, exist_ok=True)
    with open(os.path.join(outdir, stem + ".out"), "w", encoding="utf-8") as f:
        f.write(json.dumps(answer) + "\n")
    return answer


def main():
    indir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if args:
        for a in args:
            process(a if os.path.exists(a) else os.path.join(indir, a), outdir)
        return
    for name in sorted(os.listdir(indir)):
        if name.endswith(".in"):
            process(os.path.join(indir, name), outdir)


if __name__ == "__main__":
    main()
