"""Edge audit for observed crash rounds — pure Python, no scipy.

Implements the committed audit design:

- Baseline: one-sample KS test of observed crash multipliers `f` against the
  RTP-implied CDF ``P(f >= x) = RTP / x`` (i.e. ``F(x) = 1 - RTP/x`` for
  ``x >= 1``). The asymptotic Kolmogorov p-value is computed here.
- Quirk tests (each returns ``(passed: bool, detail: str)``):
  * ``fs_leak``             — regression R^2 of `f` on a deterministic
                              function of `fs` > EXPLOIT_R2 over >= 5000 samples.
  * ``kx_leak``             — a pre-crash `kx` field present that matches `f`
                              in at least one round (field ``kx_pre_crash``).
  * ``bet_size_dependence`` — |Spearman rho| of (`bu`, `bx`) vs `f` >
                              CORR_THRESH with p < 0.001.
  * ``instant_crash_excess``— observed rate of `f == 1.00` exceeds the
                              RTP-implied rate (1 - RTP) by > 5 percentage
                              points.
  * ``seed_reuse``          — replay HMAC-SHA256(server_seed, "client_seed:nonce")
                              crash formula and count exact matches.

`audit(rounds, seed_triples=None)` returns ``None`` when the baseline KS p-value
is above KS_PVAL_FAIL and no quirk passes; otherwise it returns the id of the
strongest passing quirk (largest margin over its threshold), or ``"baseline"``
when the baseline itself is rejected but no quirk is identified.
"""

from __future__ import annotations

import hashlib
import hmac
import math
from typing import Sequence

from ..config import CORR_THRESH, EXPLOIT_R2, KS_PVAL_FAIL, RTP

# Tolerance for "kx approximates f" comparisons.
KX_EPS = 0.005
# Minimum samples for the fs-leak regression test.
FS_LEAK_MIN_SAMPLES = 5000
# Instant-crash excess threshold in percentage points.
INSTANT_EXCESS_PP = 0.05
# Instant-crash rate implied by RTP.
INSTANT_IMPLIED_RATE = 1.0 - RTP
# Spearman significance threshold for the bet-size quirk.
SPEARMAN_P_FAIL = 0.001

QUIRK_IDS = (
    "fs_leak",
    "kx_leak",
    "bet_size_dependence",
    "instant_crash_excess",
    "seed_reuse",
)


# ----------------------------------------------------------------------
# Statistical helpers (stdlib only)
# ----------------------------------------------------------------------


def _rank(values: Sequence[float]) -> list[float]:
    """Average ranks for Spearman correlation (ties get the mean rank)."""

    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def _pearson(x: Sequence[float], y: Sequence[float]) -> float:
    n = len(x)
    if n < 2:
        return 0.0
    mx = sum(x) / n
    my = sum(y) / n
    cov = sum((a - mx) * (b - my) for a, b in zip(x, y))
    vx = sum((a - mx) ** 2 for a in x)
    vy = sum((b - my) ** 2 for b in y)
    if vx <= 0.0 or vy <= 0.0:
        return 0.0
    return cov / math.sqrt(vx * vy)


def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction for the incomplete beta function (Numerical Recipes)."""

    tiny = 1e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1.0 / d
    h = d
    for m in range(1, 200):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        d = 1.0 / d
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < tiny:
            d = tiny
        d = 1.0 / d
        c = 1.0 + aa / c
        if abs(c) < tiny:
            c = tiny
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-12:
            break
    return h


def _betainc(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta function I_x(a, b)."""

    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    ln_beta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    front = math.exp(ln_beta + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1.0) / (a + b + 2.0):
        return front * _betacf(a, b, x) / a
    return 1.0 - math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
        + b * math.log1p(-x) + a * math.log(x)
    ) * _betacf(b, a, 1.0 - x) / b


def _t_two_sided_p(t_stat: float, dof: int) -> float:
    """Two-sided p-value for Student's t with `dof` degrees of freedom."""

    if dof <= 0:
        return 1.0
    return _betainc(dof / 2.0, 0.5, dof / (dof + t_stat * t_stat))


def spearman(x: Sequence[float], y: Sequence[float]) -> tuple[float, float]:
    """Spearman rho and two-sided p-value (t approximation)."""

    if len(x) != len(y) or len(x) < 3:
        return 0.0, 1.0
    rho = _pearson(_rank(list(x)), _rank(list(y)))
    rho = max(-1.0, min(1.0, rho))
    n = len(x)
    if abs(rho) >= 1.0:
        return rho, 0.0
    t_stat = rho * math.sqrt((n - 2) / (1.0 - rho * rho))
    return rho, _t_two_sided_p(t_stat, n - 2)


def r_squared(observed: Sequence[float], predicted: Sequence[float]) -> float:
    """Coefficient of determination R^2 = 1 - SS_res / SS_tot."""

    n = len(observed)
    if n < 2:
        return 0.0
    mean = sum(observed) / n
    ss_tot = sum((o - mean) ** 2 for o in observed)
    if ss_tot <= 0.0:
        return 0.0
    ss_res = sum((o - p) ** 2 for o, p in zip(observed, predicted))
    return 1.0 - ss_res / ss_tot


def _kolmogorov_p(lam: float) -> float:
    """Asymptotic Kolmogorov distribution: P(K > lam)."""

    if lam <= 0.0:
        return 1.0
    total = 0.0
    for k in range(1, 101):
        term = (-1.0) ** (k - 1) * math.exp(-2.0 * (k * lam) ** 2)
        total += term
        if abs(term) < 1e-15:
            break
    return max(0.0, min(1.0, 2.0 * total))


def ks_test_rtp(values: Sequence[float]) -> tuple[float, float]:
    """One-sample KS test against F(x) = 1 - RTP/x for x >= 1 (0 below 1).

    Returns ``(D, p_value)``.
    """

    n = len(values)
    if n == 0:
        return 0.0, 1.0
    ordered = sorted(values)
    d = 0.0
    for i, x in enumerate(ordered, start=1):
        # F(x) and its left limit: the CDF has an atom at x = 1.00
        # (F jumps from 0 to 1 - RTP there), so the sup below x_i must use
        # F(x_i^-), not F(x_i).
        fx = 0.0 if x < 1.0 else 1.0 - RTP / x
        fx_left = 0.0 if x <= 1.0 else fx
        d = max(d, i / n - fx, fx_left - (i - 1) / n)
    lam = (math.sqrt(n) + 0.12 + 0.11 / math.sqrt(n)) * d
    return d, _kolmogorov_p(lam)


def cashout_feature(
    cashout_diffs: Sequence[tuple],
    bu: float,
    m: float,
) -> float:
    """c(m) = sum of cashout diff amounts with mult <= m, divided by bu.

    ``cashout_diffs`` is a list of ``(mult, amount)`` pairs — the *incremental*
    cash-out diffs streamed live by ``OnCashouts``/``OnProfits`` during the
    round. Returns 0.0 when ``bu <= 0`` or no diffs qualify.
    """

    total = 0.0
    for mult, amount in cashout_diffs:
        if float(mult) <= float(m):
            total += float(amount)
    bu_value = float(bu)
    if bu_value <= 0.0:
        return 0.0
    return total / bu_value


def test_cashout_predictive(
    rounds: Sequence[dict],
    m: float = 1.5,
) -> tuple[float, float, int]:
    """Spearman rho/p of c(m) vs f over rounds with ``f >= m``.

    Returns ``(rho, p, n_used)`` where ``n_used`` counts only rounds that
    carry both ``cashout_diffs`` (list of ``(mult, amount)`` pairs) and ``bu``.

    NOTE: this needs live-stream *incremental* cashout diffs (the
    ``OnCashouts``/``OnProfits`` deltas accumulated during the round). The
    final ``bx`` alone is survivorship, NOT predictive: cash-outs can only
    settle below the final crash ``f``, so a final-bx correlation with ``f``
    is mechanical.
    """

    features: list[float] = []
    f_values: list[float] = []
    for r in rounds:
        f = float(r["f"])
        if f < m:
            continue
        diffs = r.get("cashout_diffs")
        bu = r.get("bu")
        if diffs is None or bu is None:
            continue
        features.append(cashout_feature(diffs, float(bu), m))
        f_values.append(f)
    if len(features) < 3:
        return 0.0, 1.0, len(features)
    rho, p = spearman(features, f_values)
    return rho, p, len(features)


# This is a library function named "test_*" by design; keep pytest from
# collecting it as a test case (its `rounds` parameter is not a fixture).
test_cashout_predictive.__test__ = False  # type: ignore[attr-defined]


def crash_from_seed(server_seed: str, client_seed: str, nonce: str) -> float:
    """Provably-fair crash formula: HMAC-SHA256(server_seed, 'client_seed:nonce').

    ``r = int(h[:13], 16) / 2**52`` and
    ``crash = max(1.00, floor(100 * RTP / (1 - r)) / 100)``.
    """

    digest = hmac.new(
        server_seed.encode("utf-8"),
        f"{client_seed}:{nonce}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    r = int(digest[:13], 16) / 2**52
    if r >= 1.0:
        return 1.00
    return max(1.00, math.floor(100.0 * RTP / (1.0 - r)) / 100.0)


# ----------------------------------------------------------------------
# Quirk tests — each returns (passed: bool, detail: str)
# ----------------------------------------------------------------------


def _f_values(rounds: Sequence[dict]) -> list[float]:
    return [float(r["f"]) for r in rounds]


def check_fs_leak(rounds: Sequence[dict]) -> tuple[bool, str]:
    """Regression R^2 of f on the deterministic seed formula of fs."""

    samples = [
        (float(r["fs"]), float(r["f"]))
        for r in rounds
        if "fs" in r and r["fs"] is not None and 0.0 <= float(r["fs"]) < 1.0
    ]
    if len(samples) < FS_LEAK_MIN_SAMPLES:
        return False, f"fs samples={len(samples)} < {FS_LEAK_MIN_SAMPLES}"
    predicted = [crash_from_seed("", "", str(fs)) for fs, _ in samples]
    observed = [f for _, f in samples]
    r2 = r_squared(observed, predicted)
    return r2 > EXPLOIT_R2, f"fs R^2={r2:.4f} (threshold {EXPLOIT_R2})"


def check_kx_leak(rounds: Sequence[dict]) -> tuple[bool, str]:
    """A pre-crash kx field that already matches the final f."""

    matches = 0
    checked = 0
    for r in rounds:
        if "kx_pre_crash" not in r or r["kx_pre_crash"] is None:
            continue
        checked += 1
        if abs(float(r["kx_pre_crash"]) - float(r["f"])) <= KX_EPS:
            matches += 1
    return matches >= 1, f"kx_pre_crash matches={matches}/{checked} (eps={KX_EPS})"


def check_bet_size_dependence(rounds: Sequence[dict]) -> tuple[bool, str]:
    """|Spearman rho| of (bu, bx) vs f above CORR_THRESH with p < 0.001."""

    f_values = _f_values(rounds)
    best_rho = 0.0
    best_p = 1.0
    best_key = ""
    for key in ("bu", "bx"):
        pairs = [
            (float(r[key]), float(r["f"]))
            for r in rounds
            if r.get(key) is not None
        ]
        if len(pairs) < 3:
            continue
        rho, p = spearman([a for a, _ in pairs], [b for _, b in pairs])
        if abs(rho) > abs(best_rho) or (abs(rho) == abs(best_rho) and p < best_p):
            best_rho, best_p, best_key = rho, p, key
    passed = abs(best_rho) > CORR_THRESH and best_p < SPEARMAN_P_FAIL
    return passed, (
        f"{best_key or 'none'}: rho={best_rho:.4f} p={best_p:.3e} "
        f"(thresholds |rho|>{CORR_THRESH}, p<{SPEARMAN_P_FAIL})"
    )


def check_instant_crash_excess(rounds: Sequence[dict]) -> tuple[bool, str]:
    """Observed f == 1.00 rate exceeds RTP-implied rate by > 5 pp."""

    f_values = _f_values(rounds)
    n = len(f_values)
    if n == 0:
        return False, "no samples"
    rate = sum(1 for f in f_values if abs(f - 1.00) < 1e-9) / n
    excess = rate - INSTANT_IMPLIED_RATE
    return excess > INSTANT_EXCESS_PP, (
        f"instant rate={rate:.4f} implied={INSTANT_IMPLIED_RATE:.4f} "
        f"excess={excess:+.4f} (threshold +{INSTANT_EXCESS_PP:.2f})"
    )


def check_seed_reuse(triples: Sequence[tuple]) -> tuple[bool, str]:
    """Replay the HMAC crash formula over (server_seed, nonce, f) triples.

    `triples` entries are ``(server_seed, nonce, f)``; the client seed is the
    empty string unless a 4-tuple ``(server_seed, client_seed, nonce, f)`` is
    given. Reports the exact-match count.
    """

    if not triples:
        return False, "no seed triples"
    matches = 0
    for entry in triples:
        if len(entry) == 4:
            server_seed, client_seed, nonce, f = entry
        else:
            server_seed, nonce, f = entry
            client_seed = ""
        predicted = crash_from_seed(str(server_seed), str(client_seed), str(nonce))
        if abs(predicted - float(f)) < 1e-9:
            matches += 1
    return matches >= 1, f"exact matches={matches}/{len(triples)}"


# ----------------------------------------------------------------------
# Audit entry point
# ----------------------------------------------------------------------


def _margin_fs_leak(rounds: Sequence[dict]) -> float:
    samples = [
        float(r["fs"]) for r in rounds if r.get("fs") is not None and 0.0 <= float(r["fs"]) < 1.0
    ]
    if len(samples) < FS_LEAK_MIN_SAMPLES:
        return -1.0
    predicted = [crash_from_seed("", "", str(fs)) for fs in samples]
    observed = [float(r["f"]) for r in rounds if r.get("fs") is not None and 0.0 <= float(r["fs"]) < 1.0]
    return r_squared(observed, predicted) - EXPLOIT_R2


def _margin_bet_size(rounds: Sequence[dict]) -> float:
    best = -1.0
    for key in ("bu", "bx"):
        pairs = [(float(r[key]), float(r["f"])) for r in rounds if r.get(key) is not None]
        if len(pairs) < 3:
            continue
        rho, p = spearman([a for a, _ in pairs], [b for _, b in pairs])
        if abs(rho) > CORR_THRESH and p < SPEARMAN_P_FAIL:
            best = max(best, abs(rho) - CORR_THRESH)
    return best


def _margin_instant(rounds: Sequence[dict]) -> float:
    f_values = _f_values(rounds)
    if not f_values:
        return -1.0
    rate = sum(1 for f in f_values if abs(f - 1.00) < 1e-9) / len(f_values)
    return rate - INSTANT_IMPLIED_RATE - INSTANT_EXCESS_PP


def _margin_seed_reuse(triples: Sequence[tuple]) -> float:
    if not triples:
        return -1.0
    matches = sum(
        1
        for entry in triples
        if abs(
            crash_from_seed(
                str(entry[0]), str(entry[1] if len(entry) == 4 else ""), str(entry[-2]),
            )
            - float(entry[-1])
        )
        < 1e-9
    )
    return matches / len(triples)


def audit(
    rounds: Sequence[dict],
    seed_triples: Sequence[tuple] | None = None,
) -> str | None:
    """Audit observed rounds for exploitable edges.

    Returns ``None`` when the baseline KS test does not reject the RTP
    distribution and no quirk passes; otherwise the id of the strongest
    passing quirk, or ``"baseline"`` when the baseline is rejected but no
    quirk is identified.
    """

    quirk_results: dict[str, tuple[bool, str]] = {
        "fs_leak": check_fs_leak(rounds),
        "kx_leak": check_kx_leak(rounds),
        "bet_size_dependence": check_bet_size_dependence(rounds),
        "instant_crash_excess": check_instant_crash_excess(rounds),
    }
    if seed_triples:
        quirk_results["seed_reuse"] = check_seed_reuse(seed_triples)

    d_stat, p_value = ks_test_rtp(_f_values(rounds))
    baseline_ok = p_value > KS_PVAL_FAIL

    passing = [qid for qid, (passed, _) in quirk_results.items() if passed]
    if baseline_ok and not passing:
        return None
    if not passing:
        return "baseline"

    margins: dict[str, float] = {
        "fs_leak": _margin_fs_leak(rounds),
        "kx_leak": float(sum(1 for r in rounds if r.get("kx_pre_crash") is not None)) - 1.0,
        "bet_size_dependence": _margin_bet_size(rounds),
        "instant_crash_excess": _margin_instant(rounds),
        "seed_reuse": _margin_seed_reuse(seed_triples or ()),
    }
    return max(passing, key=lambda qid: margins.get(qid, 0.0))


__all__ = [
    "audit",
    "cashout_feature",
    "crash_from_seed",
    "ks_test_rtp",
    "r_squared",
    "spearman",
    "test_cashout_predictive",
    "check_bet_size_dependence",
    "check_fs_leak",
    "check_instant_crash_excess",
    "check_kx_leak",
    "check_seed_reuse",
]