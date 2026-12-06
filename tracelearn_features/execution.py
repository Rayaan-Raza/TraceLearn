"""Source-pattern, execution-evidence and repair-evidence features (schema 1.5).

The main blocks, none of which reads a label:

- `source`: patterns in the submission's own code (loop shapes, array sizes, integer widths).
- `evidence`: what running it against the problem's tests shows (per-test output diffs,
  sanitizer reports), in the `sandbox_runner` vocabulary.
- `repair`: for each class's inverse edits (`scripts/repair_verify.py`), whether one edit fixes
  the first failing test, or every test. The labelling rule is "the bug whose fix makes the
  first failing test pass", and this measures that directly.

`scripts/counterfactual_evidence.py` produces the run record that `execution_blocks` reads.
Every lane gets the same runner and flags, because a block measured differently per lane
becomes a fingerprint of the lane rather than evidence about the bug.

Size is deliberately absent. `static.*` size features separate the lanes (median 15 lines for
synthetic, 30 for CodeStream, 54 for PROGPedia), and the `execution` model excludes them.
"""
from __future__ import annotations

import math
import re
from typing import Any

_COMMENT = re.compile(r"//.*?$|/\*.*?\*/", re.M | re.S)
_STRING = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'')
_TYPE = r"(?:unsigned\s+|signed\s+|const\s+|static\s+)*(?:long\s+long(?:\s+int)?|long(?:\s+int)?|int|short|char|float|double|size_t|bool)"
NAN = float("nan")

# The classes with inverse edits, in the order the training features were built.
REPAIR_CLASSES = ("LOOP_BOUNDARY", "OFF_BY_ONE", "ARRAY_BOUNDS", "UNINITIALIZED_VAR", "INT_OVERFLOW",
                  "MISSING_BASE_CASE", "ASSIGN_VS_COMPARE", "WRONG_LOOP_DIR", "RANGE_CHECK")
_DIFF_FLAGS = ("is_prefix_of_expected", "expected_is_prefix", "is_suffix_of_expected", "expected_is_suffix", "empty_output",
               "reversed_tokens", "reversed_lines", "same_multiset", "all_deltas_pm1", "negative_where_positive",
               # schema 1.3: printing-only differences (sandbox_runner.compare.format_signals)
               "case_only", "alnum_equal", "expected_inside", "alpha_extra")
_FORMAT_FLAGS = ("case_only", "alnum_equal", "expected_inside")
_STATUSES = ("wrong", "crash", "timeout", "presentation")


def _balanced_end(text: str, start: int, opener: str = "(", closer: str = ")") -> int:
    depth = 0
    for k in range(start, len(text)):
        if text[k] == opener:
            depth += 1
        elif text[k] == closer:
            depth -= 1
            if depth == 0:
                return k + 1
    return -1


def _loops(code: str):
    """(kind, init, condition, update, body) for each for/while the light parser can read."""
    for m in re.finditer(r"\b(for|while)\s*\(", code):
        end = _balanced_end(code, m.end() - 1)
        if end < 0:
            continue
        head = code[m.end():end - 1]
        parts = head.split(";") if m.group(1) == "for" else ["", head, ""]
        if len(parts) != 3:
            continue
        rest = code[end:]
        ws = len(rest) - len(rest.lstrip())
        if rest.lstrip().startswith("{"):
            stop = _balanced_end(code, end + ws, "{", "}")
            body = code[end + ws:stop] if stop > 0 else rest[:300]
        else:
            body = rest.split(";", 1)[0]
        yield m.group(1), parts[0], parts[1], parts[2], body


_OUT_LIT = re.compile(r'(?:\b(?:printf|puts|fputs)\s*\(\s*|<<\s*)"((?:[^"\\]|\\.)*)"')
_SPEC = re.compile(r"%[-+ #0-9.*]*[hlLqjzt]*[a-zA-Z]|\\.")


def output_features(src: str) -> dict[str, float]:
    """How the program prints (schema 1.3; CPP_OUTPUT_FORMAT evidence). `src` has comments removed.

    out_text_lits: printed string literals that hold a word (two or more letters once printf
    conversions and escapes are removed): prompts, labels, debug text, or a word answer.
    """
    lits = [m.group(1) for m in _OUT_LIT.finditer(src)]
    return {
        "out_stmts": len(re.findall(r"\b(?:printf|puts|putchar|fputs)\s*\(|\bcout\b", src)),
        "out_text_lits": sum(bool(re.search(r"[A-Za-z]{2,}", _SPEC.sub(" ", x))) for x in lits),
        "freopen": int(bool(re.search(r"\bfreopen\s*\(", src))),
        "uses_cerr": int(bool(re.search(r"\bcerr\b|\bstderr\b", src))),
    }


def source_features(src: str) -> dict[str, float]:
    """The `source` block. Comments and string contents are ignored, except the format-string check."""
    s = _STRING.sub('""', _COMMENT.sub("", src))
    f: dict[str, float] = {}
    defs = {m.group(1): int(m.group(2)) for m in re.finditer(r"#\s*define\s+(\w+)\s+(\d+)", s)}
    defs.update({m.group(1): int(m.group(2)) for m in re.finditer(r"const\s+\w+\s+(\w+)\s*=\s*(\d+)", s)})
    sizes, vla = [], 0
    for m in re.finditer(_TYPE + r"\s+\**\s*\w+\s*\[\s*([^\]]*)\]", s):
        e = m.group(1).strip()
        if e.isdigit():
            sizes.append(int(e))
        elif e in defs:
            sizes.append(defs[e])
        elif e:
            vla += 1
    f["arr_fixed_n"] = len(sizes)
    f["arr_vla_n"] = vla
    f["arr_fixed_max_log"] = math.log10(max(sizes) + 1) if sizes else NAN
    f["arr_fixed_min_log"] = math.log10(min(sizes) + 1) if sizes else NAN
    f["heap_alloc"] = len(re.findall(r"\b(malloc|calloc|new)\b", s))
    f["uses_ll"] = int(bool(re.search(r"long\s+long|int64_t|__int64", s)))
    f["uses_long"] = int(bool(re.search(r"\blong\b", s)))
    f["uses_double"] = int(bool(re.search(r"\b(double|float)\b", s)))
    f["mult_ident"] = len(re.findall(r"\b[A-Za-z_]\w*(?:\[[^\]]*\])?\s*\*\s*[A-Za-z_(]", s))
    f["mult_assign"] = len(re.findall(r"\*=", s))
    f["pow_call"] = len(re.findall(r"\bpow\s*\(", s))
    f["accum"] = len(re.findall(r"\+=", s))
    f["fmt_ll"] = int("%lld" in src or "%ld" in src)
    f.update(output_features(_COMMENT.sub("", src)))
    n_le = n_ge = n_lt = n_gt = le_arr = lt_m1 = s1_lt = s1_le = s0_le = lp_plus = lp_minus = wrong_idx = stale = desc = 0
    for kind, init, cond, update, body in _loops(s):
        m = re.search(r"(\w+)\s*(<=|>=|<|>|!=)\s*(.+)", cond)
        if m:
            var, op, bound = m.group(1), m.group(2), m.group(3).strip()
            n_le += op == "<="
            n_lt += op == "<"
            n_ge += op == ">="
            n_gt += op == ">"
            start = re.search(r"\b" + re.escape(var) + r"\s*=\s*(\d+)\s*$", init.strip())
            first = start.group(1) if start else None
            if op == "<=" and re.search(r"\b" + re.escape(var) + r"\b\s*\]", body):
                le_arr += 1
            if op == "<" and re.search(r"-\s*1\s*$", bound):
                lt_m1 += 1
            s1_lt += first == "1" and op == "<"
            s1_le += first == "1" and op == "<="
            s0_le += first == "0" and op == "<="
            if re.search(r"\[" + re.escape(var) + r"\s*\+\s*\d+\s*\]", body):
                lp_plus += 1
            if re.search(r"\[" + re.escape(var) + r"\s*-\s*\d+\s*\]", body):
                lp_minus += 1
            if "--" in update or "-=" in update:
                desc += 1
            indices = set(re.findall(r"\[\s*([A-Za-z_]\w*)\s*\]", body))
            if indices and var not in indices:
                wrong_idx += 1
        if kind == "while":
            names = set(re.findall(r"\b[A-Za-z_]\w*\b", cond)) - {"cin", "scanf", "true", "false", "EOF"}
            if names and "scanf" not in cond and "cin" not in cond:
                updated = False
                for x in names:
                    e = re.escape(x)
                    if re.search(r"(\b" + e + r"\b\s*(=[^=]|\+\+|--|[-+*/%]=|>>))|((\+\+|--)\s*" + e + r"\b)|&\s*" + e + r"\b|>>\s*" + e + r"\b", body):
                        updated = True
                        break
                stale += not updated
    f.update(lp_le=n_le, lp_lt=n_lt, lp_ge=n_ge, lp_gt=n_gt, lp_le_idx=le_arr, lp_lt_m1=lt_m1, lp_s1_lt=s1_lt, lp_s1_le=s1_le,
             lp_s0_le=s0_le, lp_idx_plus=lp_plus, lp_idx_minus=lp_minus, lp_wrong_idx=wrong_idx, lp_stale=stale, lp_desc=desc)
    reads = 0
    for m in re.finditer(r"\b" + _TYPE + r"\s+([^;()=\[\]]+);", s):
        for var in re.findall(r"(?:^|,)\s*\*?\s*([A-Za-z_]\w*)\s*(?=,|$)", m.group(1)):
            after = s[m.end():]
            use = re.search(r"\b" + re.escape(var) + r"\b", after)
            if not use:
                continue
            ctx = after[use.start():use.end() + 6]
            if re.match(re.escape(var) + r"\s*(\+=|-=|\*=|/=|\+\+|--)", ctx) or re.match(re.escape(var) + r"\s*[<>!]=?\s*", ctx):
                reads += 1
    f["read_before_write"] = reads
    conds = re.findall(r"\bif\s*\(([^{};]*)\)", s)
    f["if_lit_cmp"] = sum(bool(re.search(r"(<=|>=|<|>|==)\s*-?\d", c)) for c in conds)
    f["if_and"] = sum("&&" in c for c in conds)
    f["if_or"] = sum("||" in c for c in conds)
    f["else_if"] = len(re.findall(r"else\s+if", s))
    f["if_strict"] = sum(bool(re.search(r"(?<![<>=!])[<>](?![=<>])", c)) for c in conds)
    f["if_nonstrict"] = sum(bool(re.search(r"[<>]=", c)) for c in conds)
    f["if_eq"] = sum("==" in c for c in conds)
    f["minus1"] = len(re.findall(r"-\s*1\b", s))
    f["plus1"] = len(re.findall(r"\+\s*1\b", s))
    return f


def evidence_features(tests: dict[str, Any] | None, runtime: dict[str, Any] | None) -> dict[str, float]:
    """The `evidence` block, from `sandbox_runner` test results and runtime reports."""
    tests = tests or {}
    rt = runtime or {}
    f: dict[str, float] = {}
    results = [x for x in (tests.get("results") or []) if isinstance(x, dict)]
    if results:
        n = len(results)
        fails = [x for x in results if x.get("status") != "pass"]
        first = fails[0] if fails else {}
        d = first.get("diff") or {}
        f.update(n=n, pass_frac=1 - len(fails) / n, ff_frac=(results.index(first) / n if fails else NAN))
        for st in _STATUSES:
            f[f"ff_{st}"] = int(first.get("status") == st)
            f[f"fr_{st}"] = sum(x.get("status") == st for x in fails) / max(len(fails), 1)
        actual, expected = d.get("actual_tokens"), d.get("expected_tokens")
        f["tok_delta"] = d.get("token_count_delta", NAN) if d else NAN
        f["tok_ratio"] = (actual / expected) if d and expected else NAN
        f["prefix_frac"] = (d.get("prefix_tokens", 0) / expected) if d and expected else NAN
        f["exp_tok_log"] = math.log10(expected + 1) if d and expected else NAN
        for k in _DIFF_FLAGS:
            f[k] = int(bool(d.get(k))) if d else NAN
        largest = d.get("max_abs_delta")
        f["maxd_log"] = math.log10(abs(largest) + 1) if largest is not None else NAN
        deltas = d.get("numeric_deltas")
        f["nd_frac"] = (len(deltas) / expected) if deltas and expected else NAN
        f["sign_delta"] = (1 if deltas[0] > 0 else -1) if deltas else NAN
        if fails:
            diffs = [x.get("diff") or {} for x in fails]
            f["fr_pm1"] = sum(bool(z.get("all_deltas_pm1")) for z in diffs) / len(fails)
            f["fr_neg"] = sum(bool(z.get("negative_where_positive")) for z in diffs) / len(fails)
            f["fr_empty"] = sum(bool(z.get("empty_output")) for z in diffs) / len(fails)
            # failing tests whose difference is only in the printing (schema 1.3)
            f["fr_fmt"] = sum(x.get("status") == "presentation" or any(bool((x.get("diff") or {}).get(k)) for k in _FORMAT_FLAGS)
                              for x in fails) / len(fails)
    san = rt.get("sanitizer") or {}
    if san.get("complete") or san.get("reports"):
        kinds = san.get("kinds") or {}
        reports = [x for x in (san.get("reports") or []) if isinstance(x, dict)]
        ks = " ".join(kinds)
        f.update(sa_avail=1, sa_oob=int("index-out-of-bounds" in ks), sa_stack=int("stack-buffer" in ks), sa_heap=int("heap-buffer" in ks),
                 sa_global=int("global-buffer" in ks), sa_signed=int("signed" in ks), sa_shift=int("shift" in ks),
                 sa_div=int("divide" in ks or "division" in ks), sa_null=int("null" in ks or "SEGV" in ks), sa_so=int("stack-overflow" in ks),
                 sa_uaf=int("use-after" in ks), sa_vla=int("vla" in ks or "dynamic-stack" in ks), sa_n=len(kinds))
        past = [x.get("elements_past_end") for x in reports if x.get("elements_past_end") is not None]
        f["sa_past_min"] = min(past) if past else NAN
        f["sa_past_max_log"] = math.log10(abs(max(past)) + 1) if past else NAN
        idx = [x.get("index") for x in reports if x.get("index") is not None]
        f["sa_neg_idx"] = int(any(i < 0 for i in idx)) if idx else NAN
        f["sa_left"] = int(any(x.get("direction") == "left" for x in reports))
        f["sa_write"] = int(any(x.get("access") == "WRITE" for x in reports))
    if "stack_overflow" in rt:
        f["rt_so"] = int(bool(rt.get("stack_overflow")))
    return f


# OFF_BY_ONE edits by kind (`repair_verify` op names), so the model can tell a loop bound from an index,
# a start value or a printed value (schema 1.4).
_OBO_KINDS = (("bound", ("bound_minus_1",)), ("index", ("index_+1", "index_-1")), ("init", ("init_0_to_1", "init_1_to_0")),
              ("output", ("output_+1", "output_-1")))
# Narrow second-set repairs (`repair_extra.NARROW_OPS`, run record `cf_narrow`); until 1.4 rule-stage inputs only.
NARROW_CLASSES = ("STALE_EXIT", "OFF_BY_ONE", "RANGE_CHECK", "ARRAY_BOUNDS", "WRONG_LOOP_DIR")


def repair_features(cf: dict[str, Any] | None, narrow: dict[str, Any] | None = None) -> dict[str, float]:
    """The `repair` block. Counts are capped; a program's candidate count is left out because it measures program shape."""
    cf = cf or {}
    f: dict[str, float] = {}
    classes = cf.get("classes") or {}
    if classes:
        n_all = n_first = 0
        for name in REPAIR_CLASSES:
            v = classes.get("CPP_" + name)
            if not v:
                continue
            key = name.lower()
            f[f"{key}_fix_first"] = min(v["fix_first"], 3)
            f[f"{key}_noreg"] = min(v["fix_first_noreg"], 3)
            f[f"{key}_fix_all"] = min(v["fix_all"], 1)
            f[f"{key}_gain"] = v["best_gain"]
            f[f"{key}_tried"] = float(v["compiled"] > 0)
            n_all += v["fix_all"] > 0
            n_first += v["fix_first"] > 0
        f["n_fix_all"] = n_all
        f["n_fix_first"] = n_first
    obo = classes.get("CPP_OFF_BY_ONE")
    if obo and obo.get("compiled"):
        ops = [str(x) for x in obo.get("ops") or []]
        for kind, heads in _OBO_KINDS:
            f[f"obo_{kind}"] = float(any(op.startswith(heads) for op in ops))
    if narrow is not None:
        nc = narrow.get("classes") or {}
        for name in NARROW_CLASSES:
            v = nc.get("CPP_" + name)
            f[f"nw_{name.lower()}_all"] = float(bool(v and v.get("fix_all")))
    uninit = cf.get("uninit")
    if uninit:
        f["uninit_differs"] = float(uninit["differs"])
        f["uninit_zero_fixes"] = float(uninit["zero_fixes"])
    return f


# Classes the fix-pair rules give a reference hunk (`scripts/reference_diff.LABELS`).
REF_CLASSES = ("LOOP_BOUNDARY", "OFF_BY_ONE", "ARRAY_BOUNDS", "UNINITIALIZED_VAR", "ASSIGN_VS_COMPARE", "WRONG_LOOP_DIR",
               "RANGE_CHECK", "STALE_EXIT", "OTHER_ERROR", "UNCLASSIFIED")


def reference_features(ref: dict[str, Any] | None) -> dict[str, float]:
    """The `ref` block, from the nearest correct program of the same problem (`reference_counterfactuals`).

    - `sim`, `hunks_log`: how close the nearest reference is, and how many token hunks separate them.
    - `hk_<cls>`: hunks of each class (fix-pair rules), capped at 3.
    - `cul_<cls>`: culprit hunks of each class, i.e. student differences that alone make the correct
      program fail the student's first failing test; `cul_n`, `cul_one` (exactly one), `cul_loop_hdr`.
    - `fwd_<cls>_first` / `fwd_<cls>_all`: a reference hunk put into the student's program fixes the
      first failing test / every test.
    Absent when the problem has no reference, so a custom problem gets NaN, not zeros.
    """
    if not ref:
        return {}
    hunks = [h for h in (ref.get("hunks") or []) if isinstance(h, dict)]
    f: dict[str, float] = {"avail": 1.0, "sim": float(ref.get("sim", NAN)),
                           "hunks_log": math.log10(float(ref.get("n_hunks", 0)) + 1)}
    if hunks:
        hk = {c: 0 for c in REF_CLASSES}
        for h in hunks:
            hk[h.get("cls", "UNCLASSIFIED")] = hk.get(h.get("cls", "UNCLASSIFIED"), 0) + 1
        for c in REF_CLASSES:
            f[f"hk_{c.lower()}"] = min(hk[c], 3)
    if "ref_passes_first" in ref:
        f["ref_ok"] = float(bool(ref["ref_passes_first"]))
    cul = ref.get("culprits")
    if cul is not None and hunks:
        cls = [hunks[i].get("cls", "UNCLASSIFIED") for i in cul if i < len(hunks)]
        f["cul_n"] = min(len(cls), 3)
        f["cul_one"] = float(len(cls) == 1)
        f["cul_loop_hdr"] = float(any(hunks[i].get("in_loop_header") for i in cul if i < len(hunks)))
        for c in REF_CLASSES:
            f[f"cul_{c.lower()}"] = min(cls.count(c), 2)
    tried = [h for h in hunks if "compiled" in h]
    if tried:
        for c in REF_CLASSES:
            mine = [h for h in tried if h.get("cls") == c]
            f[f"fwd_{c.lower()}_first"] = float(any(h.get("fix_first") for h in mine))
            f[f"fwd_{c.lower()}_all"] = float(any(h.get("fix_all") for h in mine))
        f["fwd_n_all"] = float(len({h.get("cls") for h in tried if h.get("fix_all")}))
    return f


# Bank diagnostic test tag -> the bank misconception it probes (mirrors backend cpp_mapping.TAG_TO_CODE["cpp"];
# tests/test_reference_diff.py checks the two agree).
BANK_TAG_GROUP = {
    "inclusive_upper_bound": "m01", "upper_boundary": "m01",
    "duplicate_values": "m02", "value_not_index": "m02", "value_not_position": "m02",
    "print_in_place_of_return": "m03", "return_channel": "m03",
    "index_equal_to_size": "m04", "last_valid_index": "m04", "size_one": "m04", "size_zero": "m04",
    "above_range": "m05", "below_range": "m05", "chained_comparison": "m05", "lower_bound": "m05", "upper_bound": "m05",
    "assignment_in_condition": "m06", "nonzero_input": "m06", "zero_input": "m06",
    "base_case": "m07", "no_progress": "m07", "one_step": "m07", "several_steps": "m07",
    "absent_target": "m08", "exit_condition_not_updated": "m08", "immediate_find": "m08", "last_index": "m08",
    "sentinel_not_detected": "m08",
}
_INT = re.compile(r"-?\d+")


def index_value_swap(stdin: str, expected: str, actual: str) -> bool:
    """One number printed where the input list holds the expected one at that position, or the reverse
    (CPP-M02, a position reported for a value or a value for a position). 0- or 1-based."""
    e, a = _INT.findall(expected or ""), _INT.findall(actual or "")
    if len(e) != 1 or len(a) != 1 or e == a:
        return False
    xs = [int(t) for t in _INT.findall(stdin or "")][1:]  # the first number is usually the count
    ev, av = int(e[0]), int(a[0])
    at = lambda k: xs[k] if 0 <= k < len(xs) else None  # noqa: E731
    return at(av) == ev or at(av - 1) == ev or at(ev) == av or at(ev - 1) == av


def _printed_twice(expected: str, actual: str) -> bool:
    """The expected output appears twice (CPP-M03: printed inside the function and again by the caller)."""
    e, a = (expected or "").split(), (actual or "").split()
    return bool(e) and len(a) == 2 * len(e) and (a[: len(e)] == e or a[len(e):] == e)


def bank_features(record: dict[str, Any]) -> dict[str, float]:
    """The `bank` block, for a problem whose tests carry diagnostic tags (the 40-problem bank).

    `tf_m0x`: share of the tests tagged for misconception M0x that fail (absent when the problem has no
    such test); `tf_untagged`: share of untagged tests that fail; `idx_val`, `twice`: the first failing
    test's output looks like M02 / M03. Absent for a problem without tags."""
    tags = record.get("tags") or []
    io = record.get("io") or []
    results = [x for x in ((record.get("tests") or {}).get("results") or []) if isinstance(x, dict)]
    if not results or not any(tags):
        return {}
    status = {x.get("idx", i): x.get("status") for i, x in enumerate(results)}
    groups: dict[str, list[bool]] = {}
    untagged = []
    for i, tag in enumerate(tags):
        if i not in status or status[i] == "skipped":
            continue
        failed = status[i] != "pass"
        g = BANK_TAG_GROUP.get(tag or "")
        (groups.setdefault(g, []) if g else untagged).append(failed)
    f: dict[str, float] = {f"tf_{g}": sum(v) / len(v) for g, v in groups.items()}
    if untagged:
        f["tf_untagged"] = sum(untagged) / len(untagged)
    fails = [x for x in results if x.get("status") not in ("pass", "skipped")]
    if fails and io:
        k = fails[0].get("idx", results.index(fails[0]))
        if k < len(io):
            stdin, expected = io[k]
            actual = fails[0].get("stdout_head") or ""
            f["idx_val"] = float(index_value_swap(stdin, expected, actual))
            f["twice"] = float(_printed_twice(expected, actual))
    return f


# Where a repair op edits (`repair_verify` / `repair_extra` op names). `int_to_long_long` changes a type
# and has no site here.
_SITE_OF_OP = (("loop_header", ("loop_cmp_", "loop_<", "bound_minus_1", "reverse_loop_direction")),
               ("condition", ("if_cmp_", "assign_to_eq", "add_guard")),
               ("index", ("index_", "enlarge_")),
               ("init", ("init_",)),
               ("output", ("output_",)))
OUTCOME_SITES = tuple(site for site, _ in _SITE_OF_OP)
# Computed and stored, but not model inputs: whether an output was cut depends on the lane (0.12 of
# real rows' wrong outputs against 0.001 of verified ones on 2026-12-06), so both would mark the lane.
OUTCOME_NOT_MODEL_INPUTS = ("lines_delta", "truncated")
# The stored output is cut here (`counterfactual_evidence.slim_tests`); a longer one is not read.
STDOUT_KEPT = 200


def op_site(op: str) -> str | None:
    """The part of the program a repair op edits, or None for an op with no site (a type change)."""
    for site, heads in _SITE_OF_OP:
        if op.startswith(heads):
            return site
    return None


def _line_count(text: str) -> int:
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return len(lines)


def _spearman(xs: list[float], ys: list[float]) -> float:
    def ranks(v: list[float]) -> list[float]:
        order = sorted(range(len(v)), key=v.__getitem__)
        r = [0.0] * len(v)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2
            i = j + 1
        return r
    rx, ry = ranks(xs), ranks(ys)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    vx = sum((a - mx) ** 2 for a in rx)
    vy = sum((b - my) ** 2 for b in ry)
    return cov / math.sqrt(vx * vy) if vx and vy else NAN


def outcome_features(record: dict[str, Any] | None) -> dict[str, float]:
    """The `outcome` block (schema 1.5, docs/PARALLEL_WORK_PLAN.md contract C4), over every failing test.

    Reads the run record's per-test results and diffs, its `test_profile` (one entry per test, aligned
    with the results: `size`, the first integer of the input or its token count, and `exp_lines`, the
    expected output's line count; `counterfactual_evidence.test_profile`) and its first-set repairs.
    No absolute count enters: every value is a share, a sign, a flag or a clipped difference, so a
    problem with 5 tests and one with 50 are described alike. A value that cannot be told is left out.

    Which inputs fail (needs `test_profile`, and two or more distinct sizes):
    - `fail_at_min` / `fail_at_max`: a test of the smallest / largest size fails;
    - `fail_extreme_share`: share of failing tests whose size is the smallest or the largest;
    - `pass_interior_fail_boundary`: every failing test is at an extreme size and some test of a
      size in between passes (needs three distinct sizes).
    How the output is wrong (failing tests that ran to the end and printed something different):
    - `len_delta_pm1_share`: share with exactly one token more or fewer than expected;
    - `lines_delta`: median printed-minus-expected line count, clipped to [-5, 5], over outputs that
      were stored whole (`truncated` is the share of failing outputs that were cut);
    - `last_token_only` / `first_token_only`: share whose only wrong token is the last / the first;
    - `num_delta_pm1_all`: every failing test's numbers are each off by exactly 1;
    - `num_delta_sign`: +1 when every numeric difference is positive, -1 when every one is negative, 0 if mixed;
    - `delta_grows_with_size`: the largest numeric difference rises with the input size (Spearman
      rho >= 0.8 over three or more failing tests of two or more sizes);
    - `first_diff_pos_norm`: mean position of the first wrong token, as a share of the expected tokens.
    Where the best partial repair edits (first-set repairs that fix the first failing test without
    breaking a passing one; the class with the largest gain wins):
    - `partial_site_<site>`: one of that class's fixing edits is at a loop header, a condition, an
      index, an initial value or a printed value;
    - `partial_fix_share`: share of the failing tests the best edit of any class fixes.
    """
    record = record or {}
    results = [x for x in ((record.get("tests") or {}).get("results") or []) if isinstance(x, dict)]
    fails = [x for x in results if x.get("status") not in ("pass", "skipped")]
    if not results or not fails:
        return {}
    f: dict[str, float] = {}

    profile = record.get("test_profile")
    if isinstance(profile, list) and len(profile) == len(results):
        sizes = [p.get("size") if isinstance(p, dict) else None for p in profile]
        known = [(s, x) for s, x in zip(sizes, results) if s is not None and x.get("status") != "skipped"]
        distinct = sorted({s for s, _ in known})
        if len(distinct) >= 2:
            lo, hi = distinct[0], distinct[-1]
            failed = [(s, x.get("status") != "pass") for s, x in known]
            f["fail_at_min"] = float(any(bad for s, bad in failed if s == lo))
            f["fail_at_max"] = float(any(bad for s, bad in failed if s == hi))
            bad_sizes = [s for s, bad in failed if bad]
            if bad_sizes:
                f["fail_extreme_share"] = sum(s in (lo, hi) for s in bad_sizes) / len(bad_sizes)
            if len(distinct) >= 3:
                inner_pass = any(not bad and lo < s < hi for s, bad in failed)
                f["pass_interior_fail_boundary"] = float(bool(bad_sizes) and inner_pass
                                                         and all(s in (lo, hi) for s in bad_sizes))
    else:
        sizes = [None] * len(results)

    wrong = [(i, x) for i, x in enumerate(results) if x.get("status") in ("wrong", "presentation") and x.get("diff")]
    if wrong:
        diffs = [x["diff"] for _, x in wrong]
        f["len_delta_pm1_share"] = sum(abs(d.get("token_count_delta", 0)) == 1 for d in diffs) / len(diffs)
        same_len = [d for d in diffs if d.get("token_count_delta") == 0 and (d.get("expected_tokens") or 0) >= 1]
        f["last_token_only"] = (sum(d.get("prefix_tokens") == d["expected_tokens"] - 1 for d in same_len) / len(diffs))
        # Only the first token wrong: it can be told when the tokens are numbers (one numeric delta).
        told = [d for d in diffs if d.get("numeric_deltas") is not None or d.get("token_count_delta") != 0
                or d.get("prefix_tokens") != 0]
        if told:
            f["first_token_only"] = sum(d.get("token_count_delta") == 0 and d.get("prefix_tokens") == 0
                                        and len(d.get("numeric_deltas") or []) == 1 for d in told) / len(told)
        pos = [d.get("prefix_tokens", 0) / d["expected_tokens"] for d in diffs if (d.get("expected_tokens") or 0) > 0]
        if pos:
            f["first_diff_pos_norm"] = sum(pos) / len(pos)
        numeric = [(i, d) for (i, _), d in zip(wrong, diffs) if d.get("numeric_deltas")]
        if numeric:
            deltas = [v for _, d in numeric for v in d["numeric_deltas"]]
            f["num_delta_sign"] = 1.0 if all(v > 0 for v in deltas) else -1.0 if all(v < 0 for v in deltas) else 0.0
            f["num_delta_pm1_all"] = float(len(numeric) == len(fails) and all(d.get("all_deltas_pm1") for _, d in numeric))
            pts = [(sizes[i], max(abs(v) for v in d["numeric_deltas"])) for i, d in numeric if sizes[i] is not None]
            if len(pts) >= 3 and len({s for s, _ in pts}) >= 2:
                rho = _spearman([s for s, _ in pts], [m for _, m in pts])
                f["delta_grows_with_size"] = float(not math.isnan(rho) and rho >= 0.8)
        cut = [len(x.get("stdout_head") or "") >= STDOUT_KEPT for _, x in wrong]
        f["truncated"] = sum(cut) / len(cut)
        if isinstance(profile, list) and len(profile) == len(results):
            gaps = [_line_count(x.get("stdout_head") or "") - profile[i]["exp_lines"]
                    for (i, x), c in zip(wrong, cut)
                    if not c and isinstance(profile[i], dict) and profile[i].get("exp_lines") is not None]
            if gaps:
                gaps.sort()
                mid = len(gaps) // 2
                med = gaps[mid] if len(gaps) % 2 else (gaps[mid - 1] + gaps[mid]) / 2
                f["lines_delta"] = max(-5.0, min(5.0, float(med)))

    classes = (record.get("cf") or {}).get("classes") or {}
    if classes:
        best, best_gain = None, -1.0
        for name in REPAIR_CLASSES:
            v = classes.get("CPP_" + name)
            if v and v.get("fix_first_noreg", 0) > 0 and v.get("best_gain", 0) > best_gain:
                best, best_gain = v, v.get("best_gain", 0)
        sites = {op_site(str(op)) for op in (best or {}).get("ops") or []}
        for site in OUTCOME_SITES:
            f[f"partial_site_{site}"] = float(site in sites)
        gain = max((v.get("best_gain", 0) for v in classes.values() if v), default=0)
        n = len(results)
        f["partial_fix_share"] = min(1.0, gain * n / len(fails))
    return f


def execution_blocks(record: dict[str, Any] | None) -> dict[str, dict[str, float]]:
    """`evidence`, `repair` and `outcome` blocks from one run record; empty when the program did not compile and run.

    Missing values are left out, so they become NaN downstream rather than a fabricated zero.
    """
    if not record or "error" in record or not record.get("compiled"):
        return {}
    keep = lambda block: {k: v for k, v in block.items() if not (isinstance(v, float) and math.isnan(v))}  # noqa: E731
    out = {"evidence": keep(evidence_features(record.get("tests"), record.get("runtime"))),
           "repair": keep(repair_features(record.get("cf"), record.get("cf_narrow"))),
           "outcome": keep(outcome_features(record))}
    if record.get("ref"):
        out["ref"] = keep(reference_features(record["ref"]))
    if record.get("tags"):
        out["bank"] = keep(bank_features(record))
    return out
