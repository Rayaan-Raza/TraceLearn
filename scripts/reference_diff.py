"""Diagnose a failing program by its difference from the nearest correct program of the same problem.

Search, align, repair (CLARA; Gulwani et al. PLDI'13; Verifix): pick the correct program closest to
the student's, map its identifiers onto the student's, and diff the two token streams. Each
differing hunk is then

- classified by the blind-reviewed fix-pair rules (`mine_fix_pairs.classify`, the same rules that
  label the verified CodeNet lanes), and
- transplanted into the student's program alone, and run on the tests, as `counterfactual_evidence`
  does for its own inverse edits.

The output is evidence for the model (`tracelearn_features.execution.reference_features`), never a
label: the classifier learns how far to trust it. A reference is any correct program of the problem
(the bank's reference and style variants, or other students' accepted submissions); never the
student's own later submission, which does not exist when a student is stuck.

Pure token work here; `counterfactual_evidence.reference_counterfactuals` does the runs. The live
run-record worker imports this file, so it uses only the standard library and `mine_fix_pairs`.
"""
from __future__ import annotations

import difflib
import re
from collections import Counter

from mine_fix_pairs import KEYWORDS, PRIM_TYPES, TOK, classify

MAX_REFS_SCORED = 8         # references scored exactly, after a cheap length/quick_ratio filter
MAX_HUNKS_CLASSIFIED = 40   # beyond this the reference is a different program; only counts are kept
MAX_CULPRIT_BUILDS = 16     # reverse single-hunk transplants (reference + one student hunk)
MAX_TRANSPLANTS_FWD = 8     # forward single-hunk transplants (student + one reference hunk)
MAX_HUNK_TOKENS = 12        # a hunk larger than this is a rewrite, not a fix

_COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)
_PREPROC = re.compile(r"^[ \t]*#[^\n]*", re.M)
_IDENT = re.compile(r"[A-Za-z_]\w*\Z")
_NUM = re.compile(r"\d")
# Names a program uses but does not choose: they must match exactly, not be aligned.
_FIXED = KEYWORDS | PRIM_TYPES | {
    "std", "cin", "cout", "cerr", "endl", "printf", "scanf", "puts", "gets", "getchar", "putchar", "main", "using",
    "namespace", "include", "vector", "string", "map", "set", "pair", "make_pair", "push_back", "size", "begin", "end",
    "sort", "reverse", "max", "min", "abs", "swap", "memset", "strlen", "struct", "class", "void", "static", "const",
    "switch", "case", "default", "goto", "new", "delete", "nullptr", "NULL", "true", "false", "fixed", "setprecision",
    "ios", "sync_with_stdio", "tie", "freopen", "fgets", "stdin", "stdout", "sqrt", "pow", "INT_MAX", "INT_MIN",
    "LLONG_MAX", "LLONG_MIN", "first", "second", "length", "substr", "getline", "to_string", "stoi", "atoi"}

LABELS = ("LOOP_BOUNDARY", "OFF_BY_ONE", "ARRAY_BOUNDS", "UNINITIALIZED_VAR", "ASSIGN_VS_COMPARE", "WRONG_LOOP_DIR",
          "RANGE_CHECK", "STALE_EXIT", "OTHER_ERROR", "UNCLASSIFIED")


def lex(code: str) -> tuple[list[str], list[tuple[int, int]]]:
    """Tokens and their character spans in `code`. Comments and preprocessor lines are blanked, not
    removed, so spans index the original text."""
    blank = lambda m: re.sub(r"[^\n]", " ", m.group())  # noqa: E731
    clean = _PREPROC.sub(blank, _COMMENT.sub(blank, code))
    toks, spans = [], []
    for m in TOK.finditer(clean):
        toks.append(m.group())
        spans.append(m.span())
    return toks, spans


def _is_name(t: str) -> bool:
    return bool(_IDENT.match(t)) and t not in _FIXED


def canon(toks: list[str]) -> list[str]:
    """Chosen names become one placeholder and string literals another, so distance measures structure."""
    return ["$v" if _is_name(t) else "$s" if t[:1] in "\"'" else t for t in toks]


def _ratio(a: list[str], b: list[str]) -> float:
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def nearest(student: list[str], refs: list[list[str]]) -> tuple[int, float] | None:
    """(index into refs, similarity in [0, 1]) of the closest reference by canonical token edit similarity."""
    if not refs:
        return None
    cs = canon(student)
    cands = []
    for i, r in enumerate(refs):
        cr = canon(r)
        sm = difflib.SequenceMatcher(None, cs, cr, autojunk=False)
        cands.append((sm.quick_ratio(), i, cr))
    cands.sort(key=lambda x: (-x[0], x[1]))
    best = max(((_ratio(cs, cr), -i) for _, i, cr in cands[:MAX_REFS_SCORED]))
    return -best[1], best[0]


def align_names(student: list[str], ref: list[str], with_map: bool = False):
    """`ref` with each of its chosen names renamed to the student's name in the same aligned position
    (majority vote, one-to-one), so the diff shows only real edits."""
    votes: dict[str, Counter] = {}
    sm = difflib.SequenceMatcher(None, canon(student), canon(ref), autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != "equal":
            continue
        for s, r in zip(student[i1:i2], ref[j1:j2]):
            if _is_name(s) and _is_name(r):
                votes.setdefault(r, Counter())[s] += 1
    pairs = sorted(((n, r, s) for r, c in votes.items() for s, n in c.items()), key=lambda x: (-x[0], x[1], x[2]))
    mapping, taken = {}, set()
    for _, r, s in pairs:
        if r not in mapping and s not in taken:
            mapping[r] = s
            taken.add(s)
    student_names = {t for t in student if _is_name(t)}
    out = []
    for t in ref:
        if t in mapping:
            out.append(mapping[t])
        elif _is_name(t) and t in student_names:
            out.append(t + "_ref")  # a reference name that collides with a different student name
        else:
            out.append(t)
    return (out, mapping) if with_map else out


def hunks(student: list[str], ref: list[str]) -> list[tuple[str, int, int, int, int]]:
    return [o for o in difflib.SequenceMatcher(None, student, ref, autojunk=False).get_opcodes() if o[0] != "equal"]


def hunk_class(student: list[str], ref: list[str], op) -> tuple[str, str]:
    """The fix-pair rule's class for this one hunk applied on its own."""
    _, i1, i2, j1, j2 = op
    if max(i2 - i1, j2 - j1) > MAX_HUNK_TOKENS:
        return "UNCLASSIFIED", "large hunk"
    got = classify(student, student[:i1] + ref[j1:j2] + student[i2:])
    if not got:
        return "UNCLASSIFIED", "not one edit"
    return got[0].removeprefix("CPP_"), got[1]


def join(toks: list[str]) -> str:
    """Tokens back to source text; `::` is two `:` tokens and must stay together."""
    out = ""
    for k, t in enumerate(toks):
        out += ("" if k == 0 or (t == ":" and toks[k - 1] == ":") else " ") + t
    return out


def reverse_program(ref_code: str, ref_spans: list[tuple[int, int]], ref: list[str], student: list[str], ops,
                    chosen: set[int], to_ref_names: dict[str, str]) -> str:
    """The reference with the student's version of the hunks in `chosen` (delta debugging: which of the
    student's differences break a correct program?). Student names are mapped back to the reference's."""
    out, pos = [], 0
    for k, (_, i1, i2, j1, j2) in enumerate(ops):
        if k not in chosen:
            continue
        start = ref_spans[j1][0] if j1 < len(ref_spans) else len(ref_code)
        end = ref_spans[j2 - 1][1] if j2 > j1 else start
        out.append(ref_code[pos:start])
        out.append(" " + join([to_ref_names.get(t, t) for t in student[i1:i2]]) + " ")
        pos = end
    out.append(ref_code[pos:])
    return "".join(out)


def transplant(code: str, spans: list[tuple[int, int]], ref: list[str], op) -> str:
    """The student's program with this one hunk replaced by the reference's tokens."""
    _, i1, i2, j1, j2 = op
    text = " " + join(ref[j1:j2]) + " "
    start = spans[i1][0] if i1 < len(spans) else len(code)
    end = spans[i2 - 1][1] if i2 > i1 else start
    return code[:start] + text + code[end:]


def analyse(code: str, references: list[str]) -> dict | None:
    """Nearest reference, its hunks with classes, and the transplanted programs to run (not yet run).

    None when there is no usable reference. `references` must not contain the student's own code.
    """
    student, spans = lex(code)
    pool = [lex(r)[0] for r in references if r and r.strip()]
    pool = [p for p in pool if p and p != student]
    if not student or not pool:
        return None
    best = nearest(student, pool)
    if best is None:
        return None
    k, sim = best
    ref, mapping = align_names(student, pool[k], with_map=True)
    ops = hunks(student, ref)
    ref_code = [r for r in references if r and r.strip() and lex(r)[0] == pool[k]][0]
    back = {s_: r_ for r_, s_ in mapping.items()}
    ref_spans = lex(ref_code)[1]
    out = {"n_refs": len(pool), "sim": round(sim, 4), "n_hunks": len(ops),
           "hunk_tokens": sum(max(o[2] - o[1], o[4] - o[3]) for o in ops), "hunks": []}
    if len(ops) <= MAX_HUNKS_CLASSIFIED:
        out["reverse"] = lambda chosen: reverse_program(ref_code, ref_spans, ref, student, ops, chosen, back)
    if len(ops) > MAX_HUNKS_CLASSIFIED:
        return out
    for op in ops:
        cls, why = hunk_class(student, ref, op)
        h = {"cls": cls, "why": why, "size": max(op[2] - op[1], op[4] - op[3]), "in_loop_header": _in_loop_header(student, op[1])}
        if h["size"] <= MAX_HUNK_TOKENS and "#" not in ref[op[3]:op[4]]:
            h["code"] = transplant(code, spans, ref, op)
        out["hunks"].append(h)
    return out


def _in_loop_header(toks: list[str], at: int) -> bool:
    from mine_fix_pairs import enclosing
    return enclosing(toks, min(at, len(toks))) in ("for", "while")
