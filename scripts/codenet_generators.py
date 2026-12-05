"""Seeded input generators for the CodeNet problems mined by `mine_codenet_verified.py`.

Each generator is `g(r, i) -> str`: the i-th input, edge values first (smallest and largest
values, sizes at the limit), then random inputs within the statement's constraints. Expected
outputs do not come from here: they come from agreeing accepted submissions.

Only problems with one right answer per input are listed (no special judge).
"""
from __future__ import annotations

import random
import string

E9, E18 = 10**9, 10**18


def _arr(r: random.Random, n: int, lo: int, hi: int) -> str:
    return " ".join(str(r.randint(lo, hi)) for _ in range(n))


def _pick(edge: list, r: random.Random, i: int, rand):
    return edge[i] if i < len(edge) else rand()


def _n(r: random.Random, i: int, lo: int, hi: int, small: int = 12) -> int:
    """A size: random small ones mostly, so wrong answers show on readable tests."""
    return r.randint(lo, min(hi, small)) if i % 3 else r.randint(lo, hi)


def g_p02658(r, i):  # 2<=N<=1e5, 0<=A_i<=1e18; answer -1 if product > 1e18
    edge = [[1, E18], [E9, E9], [E9, E9 + 1], [0, E18, E18], [E18, E18, 0], [2] * 60, [2] * 59 + [1], [10**6] * 3,
            [999999999, 1000000001], [10**5, 10**13], [1] * 100000, [3] * 40]
    a = _pick(edge, r, i, lambda: [r.choice([0, 1, 2, 3, 10**r.randint(1, 9), r.randint(1, E18)]) for _ in range(_n(r, i, 2, 10**5, 6))])
    return f"{len(a)}\n{' '.join(map(str, a))}\n"


def g_p02623(r, i):  # Tsundoku: N, M <= 2e5, K <= 1e9, A_i, B_i <= 1e9
    if i == 0:
        return "1 1 1\n1\n1\n"
    if i == 1:
        return f"1 1 {E9}\n{E9}\n{E9}\n"
    if i == 2:
        n = m = 200000
        return f"{n} {m} {E9}\n{_arr(r, n, 1, 10)}\n{_arr(r, m, 1, 10)}\n"
    if i == 3:
        n = m = 200000
        return f"{n} {m} {E9}\n{' '.join([str(E9)] * n)}\n{' '.join([str(E9)] * m)}\n"
    n, m = _n(r, i, 1, 200000, 8), _n(r, i, 1, 200000, 8)
    return f"{n} {m} {r.randint(1, E9 if i % 2 else 60)}\n{_arr(r, n, 1, 20)}\n{_arr(r, m, 1, 20)}\n"


def g_p02743(r, i):  # sqrt(a)+sqrt(b) < sqrt(c)
    edge = [(1, 1, 1), (1, 1, 5), (1, 1, 4), (E9, E9, E9), (249999999, 250000000, E9), (1, E9, E9),
            (2, 3, 10), (3, 4, 14), (250000000, 250000000, E9), (E9 - 1, E9, E9)]
    a, b, c = _pick(edge, r, i, lambda: (r.randint(1, E9), r.randint(1, E9), r.randint(1, E9)))
    return f"{a} {b} {c}\n"


def g_p02761(r, i):  # N<=3, M<=5, 1<=s_i<=N, 0<=c_i<=9
    edge = [(1, []), (2, []), (3, []), (1, [(1, 0)]), (2, [(1, 0)]), (3, [(1, 1), (1, 1)]), (3, [(2, 0), (2, 1)]),
            (2, [(2, 9)]), (1, [(1, 9)]), (3, [(1, 9), (2, 9), (3, 9)])]
    n, cs = _pick(edge, r, i, lambda: (lambda n: (n, [(r.randint(1, n), r.randint(0, 9)) for _ in range(r.randint(0, 5))]))(r.randint(1, 3)))
    return f"{n} {len(cs)}\n" + "".join(f"{s} {c}\n" for s, c in cs)


def g_p02983(r, i):  # 0<=L<R<=2e9, min (i*j) mod 2019
    edge = [(0, 1), (2018, 2019), (2019, 2020), (2020, 2040), (0, 2 * E9), (2 * E9 - 1, 2 * E9), (4037, 4040),
            (1999999998, 2 * E9), (1, 2018), (2017, 2018)]
    def rand():
        lo = r.randint(0, 2 * E9 - 1)
        return lo, r.randint(lo + 1, min(2 * E9, lo + r.choice([1, 5, 2018, 3000, E9])))
    l, h = _pick(edge, r, i, rand)
    return f"{l} {h}\n"


def g_p02718(r, i):  # N<=100, M<=N, distinct A_i<=1000; popular if A_i >= total/(4M)
    def rand(n=None, m=None):
        n = n or r.randint(1, 12 if i % 2 else 100)
        a = r.sample(range(1, 1001), n)
        return n, m or r.randint(1, n), a
    if i == 0:
        n, m, a = 1, 1, [1]
    elif i == 1:
        n, m, a = 4, 1, [1, 2, 3, 18]   # 18*... exact boundary: total 24, 24/(4*1)=6
    elif i == 2:
        n, m, a = 100, 100, list(range(1, 101))
    else:
        n, m, a = rand()
    return f"{n} {m}\n{' '.join(map(str, a))}\n"


def g_p02922(r, i):  # 2<=A<=20, 1<=B<=20
    edge = [(2, 1), (2, 2), (2, 20), (20, 1), (20, 20), (20, 21 - 1), (3, 5), (4, 10), (5, 5), (19, 20)]
    a, b = _pick(edge, r, i, lambda: (r.randint(2, 20), r.randint(1, 20)))
    return f"{a} {b}\n"


def g_p02584(r, i):  # |X|<=1e15, 1<=K,D<=1e15
    q = 10**15
    edge = [(0, 1, 1), (q, q, q), (-q, q, q), (q, 1, q), (-q, q, 1), (6, 2, 4), (7, 4, 3), (10, 1, 2), (-10, 5, 3),
            (q, 2, 1), (1, q, 2)]
    x, k, d = _pick(edge, r, i, lambda: (r.randint(-q, q) if i % 2 else r.randint(-50, 50), r.randint(1, q) if i % 3 else r.randint(1, 10),
                                         r.randint(1, q) if i % 4 else r.randint(1, 10)))
    return f"{x} {k} {d}\n"


def g_p03324(r, i):  # D in {0,1,2}, 1<=N<=100
    edge = [(0, 1), (0, 99), (0, 100), (1, 1), (1, 99), (1, 100), (2, 1), (2, 99), (2, 100), (2, 50)]
    d, n = _pick(edge, r, i, lambda: (r.randint(0, 2), r.randint(1, 100)))
    return f"{d} {n}\n"


def g_p02572(r, i):  # N<=2e5, 0<=A_i<=1e9; sum_{i<j} A_i A_j mod 1e9+7
    if i == 0:
        return "2\n0 0\n"
    if i == 1:
        return f"2\n{E9} {E9}\n"
    if i == 2:
        return f"200000\n{' '.join([str(E9)] * 200000)}\n"
    if i == 3:
        return f"200000\n{_arr(r, 200000, 0, E9)}\n"
    n = _n(r, i, 2, 200000, 8)
    return f"{n}\n{_arr(r, n, 0, E9 if i % 2 else 20)}\n"


def g_p02629(r, i):  # 1<=N<=1000000000000001, name in base-26 letters
    edge = [1, 2, 26, 27, 52, 53, 702, 703, 18278, 18279, 1000000000000001, 475254, 475255]
    return f"{_pick(edge, r, i, lambda: r.randint(1, 1000000000000001) if i % 2 else r.randint(1, 20000))}\n"


def g_p02802(r, i):  # N<=1e5, M<=1e5, p_i<=N, AC/WA
    if i == 0:
        return "1 0\n"
    if i == 1:
        return "1 2\n1 AC\n1 WA\n"
    if i == 2:
        return "100000 100000\n" + "".join(f"{(k % 100000) + 1} {'WA' if k % 3 else 'AC'}\n" for k in range(100000))
    if i == 3:
        return "100000 100000\n" + "".join(f"1 WA\n" for _ in range(99999)) + "1 AC\n"
    n = _n(r, i, 1, 100000, 5)
    m = r.randint(0, 12 if i % 2 else 100000)
    return f"{n} {m}\n" + "".join(f"{r.randint(1, n)} {r.choice(['AC', 'WA', 'WA'])}\n" for _ in range(m))


def g_p03160(r, i):  # Frog 1: 2<=N<=1e5, h_i<=1e4
    if i == 0:
        return "2\n1 1\n"
    if i == 1:
        return "2\n1 10000\n"
    if i == 2:
        return f"100000\n{' '.join(str(10000 if k % 2 else 1) for k in range(100000))}\n"
    if i == 3:
        return "3\n10 1 10\n"
    n = _n(r, i, 2, 100000, 10)
    return f"{n}\n{_arr(r, n, 1, 10000 if i % 2 else 30)}\n"


def g_p03695(r, i):  # N<=100, a_i<=4800; colour bands of 400, >=3200 free
    edge = [[1], [399], [400], [3199], [3200], [4800], [3200, 3200], [1, 400, 800, 1200, 1600, 2000, 2400, 2800],
            [1, 400, 800, 1200, 1600, 2000, 2400, 2800, 3200], [3200] * 100]
    a = _pick(edge, r, i, lambda: [r.choice([r.randint(1, 4800), r.randint(3100, 3300), 400 * r.randint(1, 11) - r.randint(0, 1)])
                                     for _ in range(r.randint(1, 10 if i % 2 else 100))])
    return f"{len(a)}\n{' '.join(map(str, a))}\n"


def g_p02646(r, i):  # Tag: |A|,|B|<=1e9, V,W,T<=1e9, A != B
    edge = [(1, 2, 3, 1, 1), (1, 2, 3, 1, 2), (0, 1, 1, 1, 1), (-E9, E9, E9, 1, E9), (E9, E9, -E9, 1, E9),
            (-E9, 2, E9, 1, E9), (E9, 1, -E9, 2, E9), (0, 3, 10, 1, 5), (10, 1, 0, 1, 5), (0, 2, 10, 1, 9)]
    def rand():
        a = r.randint(-E9, E9) if i % 2 else r.randint(-20, 20)
        b = a
        while b == a:
            b = r.randint(-E9, E9) if i % 2 else r.randint(-20, 20)
        big = i % 3 == 0
        return a, r.randint(1, E9 if big else 10), b, r.randint(1, E9 if big else 10), r.randint(1, E9 if big else 10)
    a, v, b, w, t = _pick(edge, r, i, rand)
    return f"{a} {v}\n{b} {w}\n{t}\n"


def g_p02641(r, i):  # 1<=X<=100, 0<=N<=100, distinct p_i<=100; nearest integer (any int) not in p
    edge = [(1, []), (100, []), (1, [1]), (100, [100]), (1, list(range(1, 101))), (100, list(range(1, 101))),
            (50, list(range(1, 101))), (6, [4, 7, 10, 6, 5]), (10, [8, 9, 10, 11]), (2, [1, 2, 3])]
    x, p = _pick(edge, r, i, lambda: (r.randint(1, 100), r.sample(range(1, 101), r.randint(0, 100 if i % 2 else 8))))
    return f"{x} {len(p)}\n{' '.join(map(str, p))}\n"


def g_p02953(r, i):  # N<=1e5, H_i<=1e9; can decrease each by at most 1 to make non-decreasing
    edge = [[1], [E9], [2, 1], [3, 1], [1, 2, 1, 1, 3], [1, 3, 2, 1], [E9, E9 - 1], [5, 4, 4], [5, 5, 4]]
    if i == len(edge):
        return "100000\n" + " ".join(str(E9 - (k % 2)) for k in range(100000)) + "\n"
    a = _pick(edge, r, i, lambda: (lambda n: [max(1, k // 2 + r.randint(-1, 1)) for k in range(n)])(_n(r, i, 1, 100000, 9)))
    return f"{len(a)}\n{' '.join(map(str, a))}\n"


def g_p03861(r, i):  # 0<=a<=b<=1e18, 1<=x<=1e18; count of multiples of x in [a,b]
    edge = [(0, 0, 1), (0, 0, E18), (1, 1, 1), (4, 8, 2), (0, 5, 1), (9, 9, 2), (0, E18, 1), (1, E18, E18),
            (E18, E18, E18), (0, E18, 3), (E18 - 1, E18, 2), (1, 2, 3)]
    def rand():
        a = r.randint(0, E18) if i % 2 else r.randint(0, 30)
        return a, r.randint(a, E18 if i % 2 else 40), r.randint(1, E18 if i % 4 == 1 else 7)
    a, b, x = _pick(edge, r, i, rand)
    return f"{a} {b} {x}\n"


def g_p02640(r, i):  # 1<=X,Y<=100; cranes 2 legs, turtles 4 legs
    edge = [(1, 1), (1, 2), (1, 4), (1, 3), (100, 200), (100, 400), (100, 100), (3, 8), (2, 100), (100, 1)]
    x, y = _pick(edge, r, i, lambda: (r.randint(1, 100), r.randint(1, 100) if i % 2 else 2 * r.randint(1, 50)))
    return f"{x} {y}\n"


def g_p02959(r, i):  # City Savers: N<=1e5, A_i, B_i <= 1e9
    if i == 0:
        return "1\n1 1\n1\n"
    if i == 1:
        return f"1\n{E9} {E9}\n{E9}\n"
    if i == 2:
        n = 100000
        return f"{n}\n{' '.join([str(E9)] * (n + 1))}\n{' '.join([str(E9)] * n)}\n"
    if i == 3:
        return "2\n3 5 2\n4 5\n"
    n = _n(r, i, 1, 100000, 6)
    hi = E9 if i % 2 else 10
    return f"{n}\n{_arr(r, n + 1, 1, hi)}\n{_arr(r, n, 1, hi)}\n"


def g_p03220(r, i):  # N<=1000, 0<=T<=50, -60<=A<=T, H_i<=1e5; unique closest T - 0.006 H to A
    while True:
        n = r.randint(1, 5 if i % 2 else 1000) if i else 1
        t = r.randint(0, 50)
        a = r.randint(-60, t)
        h = r.sample(range(0, 100001), n) if i % 3 else [r.randint(0, 100000) for _ in range(n)]
        d = sorted(abs(1000 * t - 6 * x - 1000 * a) for x in h)
        if n == 1 or d[0] != d[1]:
            return f"{n}\n{t} {a}\n{' '.join(map(str, h))}\n"


def g_p02754(r, i):  # N<=1e18, A,B>=0, 0<A+B<=1e18
    edge = [(1, 1, 0), (1, 0, 1), (8, 3, 4), (8, 0, 4), (6, 2, 4), (E18, 1, 0), (E18, E18 - 1, 1), (E18, 1, E18 - 1),
            (E18, 0, E18), (E18 - 1, 3, 4), (7, 3, 4), (10, 3, 4)]
    def rand():
        s = r.randint(1, E18) if i % 2 else r.randint(1, 20)
        a = r.randint(0, s)
        return r.randint(1, E18) if i % 2 else r.randint(1, 60), a, s - a
    n, a, b = _pick(edge, r, i, rand)
    return f"{n} {a} {b}\n"


def g_p02755(r, i):  # 1<=A<=B<=100: price with 8% tax A and 10% tax B (floors)
    edge = [(1, 1), (2, 2), (8, 10), (100, 100), (1, 100), (7, 9), (8, 9), (19, 99), (50, 63), (79, 99)]
    def rand():
        a = r.randint(1, 100)
        return a, r.randint(a, 100) if i % 2 else min(100, max(a, (a * 10) // 8 + r.randint(-1, 1)))
    a, b = _pick(edge, r, i, rand)
    return f"{a} {b}\n"


def g_p02947(r, i):  # Green Bin: N<=1e5 distinct strings of length 10, count anagram pairs
    if i == 0:
        return "2\naaaaaaaaab\nbaaaaaaaaa\n"
    if i == 1:
        return "2\nabcdefghij\nabcdefghik\n"
    if i == 2:  # all anagrams of one multiset: 1e5 strings -> ~5e9 pairs (needs 64-bit)
        import itertools
        perms = sorted({"".join(p) for p in itertools.permutations("aabbccddef")})
        out = r.sample(perms, 100000)
        return f"{len(out)}\n" + "\n".join(out) + "\n"
    alpha = "ab" if i % 2 else string.ascii_lowercase[:3]
    n = _n(r, i, 2, min(100000, len(alpha) ** 10 // 2), 8)   # distinct strings must exist
    seen, out = set(), []
    while len(out) < n:
        s = "".join(r.choice(alpha) for _ in range(10))
        if s not in seen:
            seen.add(s)
            out.append(s)
    return f"{n}\n" + "\n".join(out) + "\n"


def g_p03721(r, i):  # Big Array: N<=1e5, a_i,b_i<=1e5, K<=sum b; K-th smallest
    if i == 0:
        return "1 1\n1 1\n"
    if i == 1:
        n = 100000
        return f"{n} {n * 100000}\n" + "".join(f"100000 100000\n" for _ in range(n))
    if i == 2:
        n = 100000
        return f"{n} {n * 100000}\n" + "".join(f"{k + 1} 100000\n" for k in range(n))
    n = _n(r, i, 1, 100000, 6)
    pairs = [(r.randint(1, 100000 if i % 2 else 9), r.randint(1, 100000 if i % 2 else 4)) for _ in range(n)]
    k = r.randint(1, sum(b for _, b in pairs))
    return f"{n} {k}\n" + "".join(f"{a} {b}\n" for a, b in pairs)


def g_p03309(r, i):  # N<=2e5, A_i<=1e9: min sum |A_i - (b + i)|
    if i == 0:
        return "1\n1\n"
    if i == 1:
        return f"200000\n{' '.join([str(E9)] * 100000 + ['1'] * 100000)}\n"
    if i == 2:
        return f"2\n1 {E9}\n"
    n = _n(r, i, 1, 200000, 7)
    return f"{n}\n{_arr(r, n, 1, E9 if i % 2 else 12)}\n"


def g_p03543(r, i):  # 1000<=N<=9999: three consecutive same digits
    edge = [1000, 1110, 1112, 1111, 9999, 1222, 2221, 1121, 1211, 7777, 1001, 9998]
    return f"{_pick(edge, r, i, lambda: r.randint(1000, 9999))}\n"


def g_p03433(r, i):  # N<=10000, A<=1000: pay N with 500-yen coins and A 1-yen coins
    edge = [(1, 0), (1, 1), (500, 0), (499, 498), (499, 499), (10000, 0), (10000, 1000), (9999, 499), (501, 0), (999, 498)]
    n, a = _pick(edge, r, i, lambda: (r.randint(1, 10000), r.randint(0, 1000)))
    return f"{n}\n{a}\n"


def g_p03042(r, i):  # S: 4 digits; YYMM / MMYY / AMBIGUOUS / NA
    edge = ["0000", "0001", "0100", "1200", "0012", "1212", "1312", "1213", "0113", "1300", "0012", "9999", "0112", "1201"]
    return _pick(edge, r, i, lambda: f"{r.randint(0, 9999):04d}" if i % 2 else f"{r.randint(0, 14):02d}{r.randint(0, 14):02d}") + "\n"


def g_p02554(r, i):  # 1<=N<=1e6: sequences of digits with a 0 and a 9, mod 1e9+7
    edge = [1, 2, 3, 10, 869121, 10**6, 999999, 4, 30, 100000]
    return f"{_pick(edge, r, i, lambda: r.randint(1, 10**6) if i % 2 else r.randint(1, 20))}\n"


def g_p02682(r, i):  # cards 1/0/-1: A,B,C >= 0, 1<=K<=A+B+C<=2e9
    edge = [(1, 0, 0, 1), (0, 1, 0, 1), (0, 0, 1, 1), (2 * E9, 0, 0, 2 * E9), (0, 0, 2 * E9, 2 * E9),
            (E9, 0, E9, 2 * E9), (2, 1, 1, 3), (1, 2, 3, 4), (2 * E9 - 2, 1, 1, 2 * E9), (0, E9, E9, 2 * E9)]
    def rand():
        big = i % 2
        a, b, c = (r.randint(0, 7 * E9 // 10 if big else 6) for _ in range(3))
        if a + b + c == 0:
            a = 1
        return a, b, c, r.randint(1, a + b + c)
    a, b, c, k = _pick(edge, r, i, rand)
    return f"{a} {b} {c} {k}\n"


def g_p03289(r, i):  # 4<=|S|<=10 letters: "AC" format check
    edge = ["AtCoder", "ACoder", "AcycliC", "AtCoCo", "Atcoder", "AaCa", "ACaa", "AaaC", "AaCC", "aaCa", "AaCaaaaaaa", "AaaaaaaaCa", "AaaaaaaaaC"]
    def rand():
        n = r.randint(4, 10)
        s = [r.choice("abcxyz") for _ in range(n)]
        if r.random() < 0.8:
            s[0] = "A"
        for _ in range(r.choice([0, 1, 1, 1, 2])):
            s[r.randint(1, n - 1)] = "C"
        if r.random() < 0.2:
            s[r.randint(0, n - 1)] = r.choice("BDZ")
        return "".join(s)
    return _pick(edge, r, i, rand) + "\n"


def g_p02719(r, i):  # 0<=N<=1e18, 1<=K<=1e18: min of N, |N-K| repeated
    edge = [(0, 1), (1, 1), (7, 4), (2, 6), (E18, 1), (E18, E18), (0, E18), (E18 - 1, E18), (1, E18), (E18, 3), (5, 10)]
    n, k = _pick(edge, r, i, lambda: (r.randint(0, E18) if i % 2 else r.randint(0, 50), r.randint(1, E18) if i % 3 else r.randint(1, 20)))
    return f"{n} {k}\n"


def g_p02700(r, i):  # 1<=A,B,C,D<=100: Takahashi (A hp, B atk) vs Aoki (C hp, D atk), T first
    edge = [(1, 1, 1, 1), (100, 1, 100, 1), (1, 100, 100, 1), (10, 9, 10, 10), (46, 4, 40, 5), (100, 100, 100, 100),
            (10, 5, 10, 5), (10, 5, 11, 5), (9, 5, 10, 5), (1, 1, 100, 100)]
    a, b, c, d = _pick(edge, r, i, lambda: tuple(r.randint(1, 100) for _ in range(4)))
    return f"{a} {b} {c} {d}\n"


def g_p02725(r, i):  # lake: 2<=K<=1e6, 2<=N<=2e5, 0<=A_1<...<A_N<K
    if i == 0:
        return "2 2\n0 1\n"
    if i == 1:
        return f"{10**6} 2\n0 {10**6 - 1}\n"
    if i == 2:
        return f"{10**6} 200000\n" + " ".join(str(5 * k) for k in range(200000)) + "\n"
    if i == 3:
        return "20 3\n5 10 15\n"
    k = r.randint(2, 10**6 if i % 2 else 30)
    n = r.randint(2, min(k, 200000 if i % 3 == 0 else 8))
    return f"{k} {n}\n{' '.join(map(str, sorted(r.sample(range(k), n))))}\n"


def g_p02570(r, i):  # D,T,S <= 1e4: Yes if D <= T*S
    edge = [(1, 1, 1), (10000, 1, 10000), (10000, 1, 9999), (10000, 10000, 10000), (1000, 15, 80), (2000, 20, 100),
            (10000, 100, 100), (10000, 99, 101), (2, 1, 1), (9999, 10000, 1)]
    d, t, s = _pick(edge, r, i, lambda: tuple(r.randint(1, 10000) for _ in range(3)))
    return f"{d} {t} {s}\n"


def g_p02571(r, i):  # |T|<=|S|<=1000: min changes so T is a substring of S
    edge = [("a", "a"), ("a", "b"), ("ab", "ab"), ("ab", "b"), ("ab", "ba"), ("cabacc", "abc"), ("codeforces", "atcoder"),
            ("a" * 1000, "b" * 1000), ("a" * 1000, "a" * 999 + "b"), ("ba" * 500, "ab")]
    def rand():
        n = r.randint(1, 1000 if i % 2 else 10)
        s = "".join(r.choice("ab") for _ in range(n))
        return s, "".join(r.choice("ab") for _ in range(r.randint(1, n)))
    s, t = _pick(edge, r, i, rand)
    return f"{s}\n{t}\n"


def g_p02577(r, i):  # 0<=N<10^200000: multiple of 9?
    edge = ["0", "9", "1", "18", "123456789", "9" * 200000, "1" + "0" * 199999, "8" * 199999, "99999999999999999999", "10"]
    return _pick(edge, r, i, lambda: str(r.randint(1, 9)) + "".join(r.choice(string.digits) for _ in range(r.randint(0, 200 if i % 2 else 199999)))) + "\n"


def g_p03061(r, i):  # N<=1e5, A_i<=1e9: max gcd after replacing one element
    if i == 0:
        return "2\n1 1\n"
    if i == 1:
        return f"2\n{E9} 1\n"
    if i == 2:
        return f"3\n12 15 18\n"
    if i == 3:
        return f"100000\n{' '.join([str(E9)] * 100000)}\n"
    n = _n(r, i, 2, 100000, 8)
    g = r.choice([1, 2, 6, 7, 1000])
    a = [g * r.randint(1, E9 // g) for _ in range(n)]
    a[r.randrange(n)] = r.randint(1, E9)
    return f"{n}\n{' '.join(map(str, a))}\n"


def g_p03485(r, i):  # 1<=a,b<=100: ceil((a+b)/2)
    edge = [(1, 1), (1, 2), (100, 100), (99, 100), (1, 100), (2, 3), (7, 4), (5, 5), (50, 51), (100, 1)]
    a, b = _pick(edge, r, i, lambda: (r.randint(1, 100), r.randint(1, 100)))
    return f"{a} {b}\n"


def g_p03069(r, i):  # Stones: N<=2e5, '.' and '#': min recolours so no '#' left of '.'
    edge = [".", "#", "#.", ".#", "#.#", "##..", "..##", "#" * 200000, "#" * 100000 + "." * 100000, ".#" * 100000]
    s = _pick(edge, r, i, lambda: "".join(r.choice(".#") for _ in range(r.randint(1, 200000 if i % 3 == 0 else 12))))
    return f"{len(s)}\n{s}\n"


def g_p03244(r, i):  # even n<=1e5, v_i<=1e5: min changes to make /\/\/\ (two values, alternating, distinct)
    edge = [[1, 1], [1, 2], [1, 1, 1, 1], [3, 1, 3, 2], [105, 119, 105, 119, 105, 119], [1, 2, 1, 2, 1, 2],
            [1, 1, 2, 2], [1, 2, 2, 1], [5, 5, 5, 6, 6, 6]]
    if i == len(edge):
        return "100000\n" + " ".join("100000" for _ in range(100000)) + "\n"
    v = _pick(edge, r, i, lambda: [r.randint(1, 3 if i % 2 else 100000) for _ in range(2 * r.randint(1, 6 if i % 3 else 50000))])
    return f"{len(v)}\n{' '.join(map(str, v))}\n"


def g_p03161(r, i):  # Frog 2: N<=1e5, K<=100, h_i<=1e4
    if i == 0:
        return "2 1\n1 1\n"
    if i == 1:
        return "2 100\n1 10000\n"
    if i == 2:
        return f"100000 100\n{_arr(r, 100000, 1, 10000)}\n"
    if i == 3:
        return "3 1\n10 1 10\n"
    n = _n(r, i, 2, 100000, 10)
    return f"{n} {r.randint(1, 100 if i % 2 else 4)}\n{_arr(r, n, 1, 10000 if i % 2 else 30)}\n"


GENERATORS = {name[2:]: fn for name, fn in dict(globals()).items() if name.startswith("g_p") and callable(fn)}
