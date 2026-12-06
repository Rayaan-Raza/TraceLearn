"""Bank benchmark v2: harder, more realistic bugs on the 40 bank problems.

Driven from `scripts/eval_bank_benchmark.py` (`build --v2`, `records --v2`, `score --v2`,
`review --v2`); this module holds the generators and the scoring arithmetic so they can be tested
without a compiler.

Why: v1 (one clean operator edit per program) is saturated (accuracy 0.953, macro-F1 0.964 with the
solution style held out), so it cannot show a model gain. v2 keeps the v1 bases (styles A and B and
each problem's reference solution, comments stripped; never styles C/D, which are training lanes)
and replaces the bugs with four harder sources:

- `template`  the learned edit templates of real CodeNet student fixes (`learned_mutants`);
- `two_bug`   two different classes' single edits in one program. The label is the class whose
              single-edit repair alone makes the first failing test pass; if neither or both do,
              OTHER_ERROR;
- `near_miss` OTHER_ERROR bugs that look like a misconception but are not one: a wrong formula,
              output in the wrong order, a missing case;
- `m02_m03`   the rule-only bank codes: value vs position (`M02_INDEX_VALUE`) and print vs return
              (`M03_MISSING_RETURN`), from small operators and the bank's own variant programs.

Every program compiles, fails at least one bank test the way its class needs
(`build_bank_synthetic.failure_fits`), and is not already a dataset row.
"""
from __future__ import annotations

import hashlib
import math
import random
import re
from collections import Counter, defaultdict
from typing import Iterable

P = "CPP_"
OTHER = "CPP_OTHER_ERROR"
M02 = "M02_INDEX_VALUE"
M03 = "M03_MISSING_RETURN"
RULE_ONLY = (M02, M03)
# The classifier never names these: their probability is folded into OTHER_ERROR
# (`xgb_classifier.RULE_ONLY_CLASSES`). As served (`confidence.MODEL_MASKED_CLASSES`), the rules
# naming one stand over the classifier's OTHER_ERROR when a diagnostic test of it stopped
# (`fuse_diagnosis` decides that; `eval_bank_benchmark._fused_primary` passes `stopped`).
MASKED = ("CPP_MISSING_BASE_CASE", "CPP_WRONG_LOOP_DIR")
BANK_CODE = {"CPP-M02": M02, "CPP-M03": M03}
SOURCES = ("template", "two_bug", "near_miss", "m02_m03")

Edit = tuple[int, int, str]          # (start, end) in the base, replacement text
Mutant = tuple[str, str, str]        # (code, text before, text after)


# ------------------------------------------------------------------ text

def strip_comments(code: str) -> str:
    """Remove // and /* */ comments, leaving string and character literals alone.

    The reference solutions carry a `// Target misconception: CPP-M0x` header. A reviewer (and a
    student's real code) would not have it, so every base loses its comments before any edit.
    """
    out, i, n = [], 0, len(code)
    while i < n:
        c = code[i]
        if c in "\"'":
            j = i + 1
            while j < n and code[j] != c:
                j += 2 if code[j] == "\\" else 1
            out.append(code[i:j + 1])
            i = j + 1
        elif code.startswith("//", i):
            j = code.find("\n", i)
            i = n if j < 0 else j
        elif code.startswith("/*", i):
            j = code.find("*/", i + 2)
            i = n if j < 0 else j + 2
        else:
            out.append(c)
            i += 1
    text = "".join(out)
    text = re.sub(r"[ \t]+\n", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"


def edit_of(base: str, mutant: str) -> Edit:
    """The one contiguous edit that turns `base` into `mutant` (common prefix and suffix kept)."""
    p = 0
    m = min(len(base), len(mutant))
    while p < m and base[p] == mutant[p]:
        p += 1
    s = 0
    while s < m - p and base[len(base) - 1 - s] == mutant[len(mutant) - 1 - s]:
        s += 1
    return p, len(base) - s, mutant[p:len(mutant) - s]


def combine(base: str, e1: Edit, e2: Edit) -> str | None:
    """`base` with both edits applied, or None when they touch or overlap."""
    a, b = sorted((e1, e2))
    if a[1] >= b[0]:   # a gap of at least one character, so neither edit rewrites the other's text
        return None
    return base[:a[0]] + a[2] + base[a[1]:b[0]] + b[2] + base[b[1]:]


def short(label: str) -> str:
    return label[len(P):] if label.startswith(P) else label


def stable_id(*parts: str) -> str:
    return hashlib.md5("|".join(parts).encode()).hexdigest()[:10]


# ------------------------------------------------------ two-bug labelling

def first_failure(statuses: list[str]) -> int | None:
    return next((i for i, s in enumerate(statuses) if s != "pass"), None)


def two_bug_label(class1: str, class2: str, only1: list[str], only2: list[str], both: list[str]) -> str:
    """The class whose single-edit repair fixes the first failing test of the two-bug program.

    `only1` are the test statuses of the program with only edit 1 (that is, edit 2 repaired),
    `only2` with only edit 2, `both` with both. Repairing edit 1 leaves `only2`: if that passes the
    first failing test, edit 1 caused it. Exactly one such class names the program; neither (the
    failure needs both bugs) or both (impossible unless the runs disagree) give OTHER_ERROR.
    """
    t = first_failure(both)
    if t is None or t >= len(only1) or t >= len(only2):
        return OTHER
    fixes1 = only2[t] == "pass"
    fixes2 = only1[t] == "pass"
    if fixes1 and not fixes2:
        return class1
    if fixes2 and not fixes1:
        return class2
    return OTHER


# ------------------------------------------------- near-miss OTHER_ERROR

def _skip_line(line: str) -> bool:
    return bool(re.search(r"\b(?:for|while)\s*\(|#include|\bcin\b|scanf|return\s+[A-Za-z_]\w*\s*\(", line))


def _line_at(code: str, pos: int) -> str:
    s = code.rfind("\n", 0, pos) + 1
    e = code.find("\n", pos)
    return code[s:e if e >= 0 else len(code)]


def _in_brackets(code: str, pos: int) -> bool:
    line_start = code.rfind("\n", 0, pos) + 1
    seg = code[line_start:pos]
    return seg.count("[") > seg.count("]")


def m_wrong_formula(code: str) -> list[Mutant]:
    """An arithmetic operator between two names (never `+ 1` / `- 1`, never in a loop header or an index)."""
    out = []
    swaps = {"*": "+", "+": "-", "-": "+", "/": "*", "%": "/", "+=": "-=", "-=": "+=", "*=": "+="}
    pat = re.compile(r"(?<=[\w)\]])\s*(\+=|-=|\*=|(?<![+\-*/<>=!&|])[*+\-/%](?![+\-=>*/]))\s*(?=[A-Za-z_(])")
    for m in pat.finditer(code):
        op = m.group(1)
        line = _line_at(code, m.start())
        if _skip_line(line) or _in_brackets(code, m.start()) or "<<" in line and op in ("+", "-") and '"' in line:
            continue
        if op in ("*", "/", "%") and re.match(r"\s*\w+\s*\*\s*\w+\s*=", line):
            continue          # `T * name = ...`: a pointer declaration, not arithmetic
        new = swaps[op]
        s, e = m.start(1), m.end(1)
        out.append((code[:s] + new + code[e:], line.strip()[:120], f"{op} -> {new}"))
    return out


def m_wrong_order(code: str) -> list[Mutant]:
    """Two printed items swap places, or two output strings of an if/else swap."""
    out = []
    for m in re.finditer(r"<<\s*([A-Za-z_][\w.\[\]()+\- ]*?)\s*<<\s*(\"[^\"]*\"|'[^']*')\s*<<\s*([A-Za-z_][\w.\[\]()+\- ]*?)\s*(?=<<|;)", code):
        a, sep, b = m.group(1).strip(), m.group(2), m.group(3).strip()
        if a != b:
            new = f"<< {b} << {sep} << {a} "
            out.append((code[:m.start()] + new + code[m.end():], m.group(0).strip(), new.strip()))
    lits = [m for m in re.finditer(r"\"([A-Za-z][A-Za-z ]*)(\\n)?\"", code)]
    for x, y in zip(lits, lits[1:]):
        between = code[x.end():y.start()]
        if x.group(1) != y.group(1) and "else" in between and len(between) < 160 and not re.search(r"\b(?:for|while)\b", between):
            new = code[:x.start()] + y.group(0) + between + x.group(0) + code[y.end():]
            out.append((new, f"{x.group(0)} ... {y.group(0)}", f"{y.group(0)} ... {x.group(0)}"))
    return out


def _stmt_end(code: str, i: int) -> int | None:
    """End (exclusive) of the statement or `{...}` block starting at `i` (after whitespace)."""
    while i < len(code) and code[i].isspace():
        i += 1
    if i >= len(code):
        return None
    if code[i] == "{":
        depth = 0
        for j in range(i, len(code)):
            depth += code[j] == "{"
            depth -= code[j] == "}"
            if depth == 0:
                return j + 1
        return None
    j = code.find(";", i)
    return None if j < 0 else j + 1


def _paren_end(code: str, o: int) -> int | None:
    depth = 0
    for j in range(o, len(code)):
        depth += code[j] == "("
        depth -= code[j] == ")"
        if depth == 0:
            return j
    return None


def _recursive_spans(code: str) -> list[tuple[int, int]]:
    spans = []
    for f in re.finditer(r"\b[A-Za-z_][\w:<>]*\s+([A-Za-z_]\w*)\s*\([^;{)]*\)\s*\{", code):
        if f.group(1) in ("main", "if", "while", "for", "switch"):
            continue
        end = _stmt_end(code, f.end() - 1)
        if end and re.search(rf"\b{f.group(1)}\s*\(", code[f.end():end]):
            spans.append((f.start(), end))
    return spans


def m_missing_case(code: str) -> list[Mutant]:
    """An `else if` branch, or an early special case that prints and returns, is left out.

    Never inside a recursive function (that would be MISSING_BASE_CASE), never an input check.
    """
    out = []
    rec = _recursive_spans(code)
    inside = lambda p: any(s <= p < e for s, e in rec)  # noqa: E731
    for m in re.finditer(r"\belse\s+if\s*\(", code):
        c = _paren_end(code, m.end() - 1)
        end = c and _stmt_end(code, c + 1)
        if end and not inside(m.start()):
            s = m.start()
            out.append((code[:s] + code[end:].lstrip(" "), code[s:end].strip()[:120], "(case removed)"))
    for m in re.finditer(r"(?m)^[ \t]*if\s*\(", code):
        c = _paren_end(code, m.end() - 1)
        end = c and _stmt_end(code, c + 1)
        if not end or inside(m.start()):
            continue
        cond, body = code[m.end() - 1:c + 1], code[c + 1:end]
        if re.search(r"cin|scanf|getline", cond) or re.search(r"\belse\b", code[end:end + 12]):
            continue
        if re.search(r"(?:cout|printf|puts)", body) and re.search(r"\breturn\b", body):
            out.append((code[:m.start()] + code[end:].lstrip("\n"), code[m.start():end].strip()[:120], "(special case removed)"))
    return out


def m_near_miss(code: str) -> list[tuple[str, str, str, str]]:
    """[(kind, code, before, after)] over the three near-miss operators."""
    return ([("formula", *x) for x in m_wrong_formula(code)] + [("order", *x) for x in m_wrong_order(code)]
            + [("missing_case", *x) for x in m_missing_case(code)])


# --------------------------------------------------------------- M02, M03

INDEX_NAMES = r"(?:i|j|k|idx|pos|index|best_i|bi)"


def m_index_value(code: str) -> list[Mutant]:
    """Value and position confused: a position is stored or printed where the value belongs, or the reverse."""
    out = []
    # `pos = i;` where `X[i]` is near: the value is stored in place of the position.
    for m in re.finditer(rf"(?<![\w.])([A-Za-z_]\w*)\s*=\s*({INDEX_NAMES})\s*;", code):
        if m.group(1) == m.group(2):
            continue
        arr = list(re.finditer(rf"([A-Za-z_]\w*)\s*\[\s*(?:static_cast<[^>]+>\(\s*)?{m.group(2)}\s*\)?\s*\]", code[max(0, m.start() - 300):m.start()]))
        if arr and not re.match(r"\s*(?:int|long|size_t|auto|std::size_t)\b", _line_at(code, m.start())):
            new = f"{m.group(1)} = {arr[-1].group(0)};"
            out.append((code[:m.start()] + new + code[m.end():], m.group(0), new))
    # `best = v[i];` -> `best = i;`: the position is kept where the value belongs.
    for m in re.finditer(rf"(?<![\w.\[])([A-Za-z_]\w*)\s*=\s*([A-Za-z_]\w*)\s*\[\s*({INDEX_NAMES})\s*\]\s*;", code):
        line = _line_at(code, m.start())
        if re.search(r"\bcin\b|scanf", line):
            continue
        new = f"{m.group(1)} = {m.group(3)};"
        out.append((code[:m.start()] + new + code[m.end():], m.group(0), new))
    # Printing: `<< X[e]` -> `<< e` (the position printed), `<< i` -> `<< X[i]` (the value printed).
    for m in re.finditer(r"<<\s*([A-Za-z_]\w*)\s*\[([^\[\];]+)\]", code):
        idx = m.group(2).strip()
        if re.fullmatch(r"\d+", idx):
            continue
        new = f"<< {idx}" if re.fullmatch(r"[\w.()]+", idx) else f"<< ({idx})"
        out.append((code[:m.start()] + new + code[m.end():], m.group(0), new))
    for m in re.finditer(rf"<<\s*({INDEX_NAMES})\s*(?=<<|;)", code):
        arr = list(re.finditer(rf"([A-Za-z_]\w*)\s*\[\s*{m.group(1)}\s*\]", code[max(0, m.start() - 300):m.start()]))
        if arr:
            new = f"<< {arr[-1].group(1)}[{m.group(1)}] "
            out.append((code[:m.start()] + new + code[m.end():], m.group(0).strip(), new.strip()))
    return out


def m_print_return(code: str) -> list[Mutant]:
    """A function prints its result and returns 0, and the caller prints what it returns (CPP-M03)."""
    out = []
    std = "" if re.search(r"using\s+namespace\s+std\s*;", code) else "std::"
    has_stream = "<iostream>" in code or "bits/stdc++" in code
    for f in re.finditer(r"(?m)^(?:static\s+)?(int|long long|long|bool|double|unsigned|std::size_t|size_t)\s+([A-Za-z_]\w*)\s*\(([^)]*)\)\s*\{", code):
        name = f.group(2)
        if name == "main":
            continue
        end = _stmt_end(code, f.end() - 1)
        if not end:
            continue
        body = code[f.end():end - 1]
        if re.search(rf"\b{name}\s*\(", body):
            continue                       # recursive: printing there is a different story
        if not re.search(rf"(?:<<|=|\(|,)\s*{name}\s*\(", code[end:]):
            continue                       # the caller must use the returned value
        rets = list(re.finditer(r"\breturn\s+([^;]+);", body))
        if not rets:
            continue
        nl = "endl" if std == "" else "'\\n'"
        fmt = "%lld" if "long" in f.group(1) else ("%f" if f.group(1) == "double" else "%d")
        for keep_value in (False, True):   # returns 0 after printing / prints and also returns the value
            pieces, last = [], 0
            for r in rets:
                expr = r.group(1).strip()
                show = f"{std}cout << {expr} << {nl};" if has_stream else f'printf("{fmt}\\n", {expr});'
                pieces += [body[last:r.start()], f"{{ {show} return {expr if keep_value else 0}; }}"]
                last = r.end()
            new_body = "".join(pieces) + body[last:]
            out.append((code[:f.end()] + new_body + code[end - 1:], rets[-1].group(0),
                        "(prints the result, also returns it)" if keep_value else "(prints the result, returns 0)"))
    return out


# ------------------------------------------------------------- selection

def cap_select(items: list[dict], per_problem: int, per_source_class: int, seed: int) -> list[dict]:
    """A seeded sample: at most `per_problem` programs per (class, problem) and
    `per_source_class` per (class, source). Items with `keep_all` are always kept."""
    pool = list(items)
    random.Random(seed).shuffle(pool)
    pool.sort(key=lambda x: (not x.get("keep_all"), x["base"] == "R"))   # stable: student styles first
    n_cp, n_cs, kept = Counter(), Counter(), []
    for it in pool:
        cp, cs = (it["label"], it["problem"]), (it["label"], it["source"])
        if not it.get("keep_all") and (n_cp[cp] >= per_problem or n_cs[cs] >= per_source_class):
            continue
        n_cp[cp] += 1
        n_cs[cs] += 1
        kept.append(it)
    return kept


# ---------------------------------------------------------------- scoring

def prf(pairs: list[tuple[str | None, str]], cls: str, weights: list[float] | None = None) -> tuple[float, float, float, float]:
    """(precision, recall, F1, support) for one class; with `weights`, each program counts its weight."""
    w = weights or [1.0] * len(pairs)
    tp = sum(x for (a, b), x in zip(pairs, w) if a == cls and b == cls)
    fp = sum(x for (a, b), x in zip(pairs, w) if a == cls and b != cls)
    fn = sum(x for (a, b), x in zip(pairs, w) if b == cls and a != cls)
    pr = tp / (tp + fp) if tp + fp else 0.0
    rc = tp / (tp + fn) if tp + fn else 0.0
    return pr, rc, (2 * pr * rc / (pr + rc) if pr + rc else 0.0), tp + fn


def macro(pairs: list[tuple[str | None, str]], weights: list[float] | None = None) -> float:
    classes = sorted({b for _, b in pairs})
    return sum(prf(pairs, c, weights)[2] for c in classes) / len(classes) if classes else 0.0


def problem_weights(problems: list[str]) -> list[float]:
    """Each problem counts once in total: a program weighs 1 / (programs of its problem)."""
    n = Counter(problems)
    return [1.0 / n[p] for p in problems]


def summary(pairs: list[tuple[str | None, str]], problems: list[str]) -> dict[str, float]:
    named = [(a, b) for a, b in pairs if a not in (None, OTHER)]
    others = [(a, b) for a, b in pairs if b == OTHER]
    n = max(len(pairs), 1)
    return {
        "programs": len(pairs),
        "accuracy": sum(a == b for a, b in pairs) / n,
        "macro_f1": macro(pairs),
        "macro_f1_problem_weighted": macro(pairs, problem_weights(problems)),
        "precision_named": sum(a == b for a, b in named) / max(len(named), 1),
        "named": len(named),
        "false_alarm_other": sum(a not in (None, OTHER) for a, _ in others) / max(len(others), 1),
        "other_programs": len(others),
        "abstained": sum(a is None for a, _ in pairs) / n,
    }


def fused_label(model_label: str | None, fused_primary: str | None) -> str | None:
    """The system's answer: a misconception the fusion keeps although the classifier cannot name it
    (rule-only, or masked into the classifier's OTHER_ERROR), else the model's decision.

    Not mirrored: when the classifier abstains the served fusion lets the rules name any class;
    here an abstention stays an abstention for every class but the rule-only ones."""
    if fused_primary in RULE_ONLY or (fused_primary in MASKED and model_label == OTHER):
        return fused_primary
    return model_label


def diagnostic_failures(tests: list[dict], statuses: list[str]) -> list[tuple[str, bool]]:
    """(diagnostic tag, passed) for every diagnostic bank test, in order."""
    return [(t["diagnostic_tag"], s == "pass") for t, s in zip(tests, statuses)
            if t.get("db_type") == "diagnostic" and t.get("diagnostic_tag")]


def group(items: Iterable[dict], key) -> dict:
    out = defaultdict(list)
    for it in items:
        out[key(it)].append(it)
    return out


def nan_or(v) -> float:
    return math.nan if v is None else float(v)
