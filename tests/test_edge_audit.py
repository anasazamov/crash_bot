import random

from multiplier_demo.config import RTP
from multiplier_demo.strategy.edge_audit import (
    audit,
    cashout_feature,
    crash_from_seed,
    ks_test_rtp,
    spearman,
    test_cashout_predictive,
    check_bet_size_dependence,
    check_instant_crash_excess,
    check_kx_leak,
    check_seed_reuse,
)


def sample_rtp_rounds(n: int, seed: int = 42) -> list[dict]:
    """Synthetic rounds drawn from P(f >= x) = RTP/x via inverse transform."""

    rng = random.Random(seed)
    rounds = []
    for _ in range(n):
        u = rng.random()
        f = RTP / (1.0 - u) if u < 1.0 else 1.0
        f = max(1.00, f)
        rounds.append({"f": round(f, 2)})
    return rounds


def test_pure_rtp_sample_yields_no_edge() -> None:
    rounds = sample_rtp_rounds(20000, seed=7)
    assert audit(rounds) is None


def test_baseline_ks_rejects_biased_sample() -> None:
    # Everything crashes at 1.05: far from the RTP distribution.
    rounds = [{"f": 1.05} for _ in range(500)]
    d_stat, p_value = ks_test_rtp([r["f"] for r in rounds])
    assert d_stat > 0.5
    assert p_value < 0.05


def test_bet_size_correlation_flags_quirk() -> None:
    rng = random.Random(1)
    rounds = []
    for _ in range(3000):
        u = rng.random()
        f = max(1.00, round(RTP / (1.0 - u), 2))
        bu = round(f + rng.gauss(0.0, 0.01), 4)
        rounds.append({"f": f, "bu": bu})

    passed, detail = check_bet_size_dependence(rounds)
    assert passed is True
    assert "bu" in detail

    assert audit(rounds) == "bet_size_dependence"


def test_weak_correlation_below_threshold() -> None:
    rng = random.Random(2)
    rounds = []
    for _ in range(500):
        u = rng.random()
        f = max(1.00, round(RTP / (1.0 - u), 2))
        bu = round(rng.random() * 100, 4)  # unrelated to f
        rounds.append({"f": f, "bu": bu})

    passed, _ = check_bet_size_dependence(rounds)
    assert passed is False


def test_kx_leak_check() -> None:
    rounds = [
        {"f": 2.31, "kx_pre_crash": 2.31},
        {"f": 1.44, "kx_pre_crash": 9.99},
    ]
    passed, detail = check_kx_leak(rounds)
    assert passed is True
    assert "1/2" in detail

    no_leak, _ = check_kx_leak([{"f": 2.31, "kx_pre_crash": 5.0}])
    assert no_leak is False


def test_instant_crash_excess_check() -> None:
    # 12% instant crashes vs ~3% implied -> excess > 5 pp.
    rounds = [{"f": 1.00} for _ in range(120)] + [{"f": 3.0} for _ in range(880)]
    passed, detail = check_instant_crash_excess(rounds)
    assert passed is True
    assert "excess" in detail

    normal = sample_rtp_rounds(5000, seed=3)
    passed, _ = check_instant_crash_excess(normal)
    assert passed is False


def test_seed_reuse_formula_replay() -> None:
    triples = [
        ("server-seed-1", "client-seed-1", "0", None),
    ]
    # Build triples whose f is exactly what the formula produces.
    built = []
    for nonce in ("0", "1", "2"):
        f = crash_from_seed("server-seed-1", "client-seed-1", nonce)
        built.append(("server-seed-1", "client-seed-1", nonce, f))
    built.append(("server-seed-1", "client-seed-1", "3", 1.23))  # wrong f

    passed, detail = check_seed_reuse(built)
    assert passed is True
    assert "3/4" in detail

    # 3-tuple form uses an empty client seed.
    triple3 = ("s", "5", crash_from_seed("s", "", "5"))
    passed, _ = check_seed_reuse([triple3])
    assert passed is True


def test_spearman_known_values() -> None:
    x = [1.0, 2.0, 3.0, 4.0, 5.0]
    y = [2.0, 4.0, 6.0, 8.0, 10.0]
    rho, p = spearman(x, y)
    assert abs(rho - 1.0) < 1e-9
    assert p < 0.001

    rho, p = spearman(x, [5.0, 4.0, 3.0, 2.0, 1.0])
    assert abs(rho + 1.0) < 1e-9


def test_crash_from_seed_bounds() -> None:
    value = crash_from_seed("seed", "client", "0")
    assert value >= 1.00
    assert value < 1000.0


# ----------------------------------------------------------------------
# Round-3: c(m) cashout feature and its predictive test
# ----------------------------------------------------------------------


def test_cashout_feature_computation() -> None:
    diffs = [(1.2, 10.0), (2.5, 5.0)]
    # Only the 1.2 cash-out is <= 1.5: 10.0 / 5.0 = 2.0
    assert cashout_feature(diffs, 5.0, 1.5) == 2.0
    # Both qualify: (10.0 + 5.0) / 5.0 = 3.0
    assert cashout_feature(diffs, 5.0, 3.0) == 3.0
    # bu <= 0 guard and empty diffs.
    assert cashout_feature(diffs, 0.0, 1.5) == 0.0
    assert cashout_feature([], 5.0, 1.5) == 0.0


def test_cashout_predictive_synthetic() -> None:
    # c(1.5) increases monotonically with f -> rho close to +1.
    rounds = []
    for i, f in enumerate([1.5, 2.0, 2.5, 3.0]):
        rounds.append(
            {
                "f": f,
                "bu": 10.0,
                "cashout_diffs": [(1.2, 10.0 * (i + 1))],
            }
        )
    rho, p, n_used = test_cashout_predictive(rounds)
    assert n_used == 4
    assert rho > 0.99
    assert p < 0.05

    # Rounds below m=1.5 and rounds without diffs/bu are excluded.
    rounds.append({"f": 1.2, "bu": 10.0, "cashout_diffs": [(1.1, 5.0)]})
    rounds.append({"f": 4.0})
    rho, p, n_used = test_cashout_predictive(rounds)
    assert n_used == 4