# Blind review protocol: bank benchmark v2 (agent reviewers)

You label buggy C/C++ programs with the single misconception that explains the **first failing
test**. Work alone: never open another reviewer's output, `key.json`, `benchmark.jsonl`, any
`.jsonl`/`.csv` under `data/`, any script, model, report or rule output. Read only the shard files
you were given and this protocol.

## What you see per item
- The problem title and its tests in the order they run (stdin -> expected output), when known.
- The edit that makes the program correct (a unified diff, buggy -> correct). It may change one
  place or several.
- The buggy program.

## Output
Write ONE JSON file per shard (path given in your task), shaped exactly like

    {"BB-0001": ["CPP_OTHER_ERROR", 2, "short reason"], "BB-0002": ["M02_INDEX_VALUE", 3, "prints i, not v[i]"]}

`[label, confidence 1-3, note]`. 3 = certain, 2 = likely, 1 = a guess. Every item in the shard needs
an entry. Use `UNCERTAIN` (confidence 1) only when you truly cannot decide.

## The rule
Label the misconception that **causes the first failing test**: run the tests in order in your head
on the buggy program; the first one whose output differs (or that crashes or hangs) is the first
failing test. If the diff fixes more than one bug, label the one whose fix alone makes that test
pass. If no single fix does (the test needs both fixed), or none of the classes fits, label
`CPP_OTHER_ERROR`.

## Classes
| Label | Pick it when | Not when |
|---|---|---|
| CPP_LOOP_BOUNDARY | a loop-test comparison operator is wrong (`<=` vs `<`, `< n+1`); changing only the operator fixes it | the operator is right and an index/start is off → OFF_BY_ONE |
| CPP_OFF_BY_ONE | an index, count or start value is off by one (`a[i+1]`, start at 1, `n` vs `n-1`) with the loop operator right | the array is far too small → ARRAY_BOUNDS |
| CPP_ARRAY_BOUNDS | an access is more than one past either end, an index comes from an unbounded input value, or an array/vector is smaller than the input needs | exactly one past the end from `<=` → LOOP_BOUNDARY |
| CPP_UNINITIALIZED_VAR | a declared variable is read before it is set on some path | it is set on every path first |
| CPP_INT_OVERFLOW | a value outgrows `int`: small tests pass, large fail; products or sums of big inputs | the formula itself is wrong |
| CPP_MISSING_BASE_CASE | a recursion has no reachable stopping case (stack overflow, crash, timeout) | the base case exists but returns the wrong value → OTHER |
| CPP_ASSIGN_VS_COMPARE | `=` written in a condition where `==` was meant | the assignment is deliberate |
| CPP_WRONG_LOOP_DIR | a loop runs the wrong way for the task (counts down instead of up, or the reverse); output reversed or wrong | order is irrelevant |
| CPP_RANGE_CHECK | a validation/threshold condition is wrong at a range edge (`<` vs `<=` in an `if`, wrong constant, `\|\|` for `&&`, a chained comparison `a<=x<b`) | a loop bound is wrong → LOOP_BOUNDARY |
| CPP_STALE_EXIT | a loop condition reads a variable the body never updates, so it never ends (or ends at once) | the update exists but is wrong arithmetic |
| M02_INDEX_VALUE | a position (index) is reported or stored where the element's value belongs, or a value where the position belongs (`cout << i` for `cout << v[i]`, `pos = v[i]` for `pos = i`) | the index is merely off by one → OFF_BY_ONE |
| M03_MISSING_RETURN | a function prints its result instead of returning it (prints, then returns 0 or returns it as well), so the caller's output is wrong | the function returns a wrong value without printing → OTHER |
| CPP_OTHER_ERROR | a real bug that is none of the above: wrong formula or operator, outputs printed in the wrong order or swapped between branches, a whole case or branch missing, wrong output text, a different problem | — |

## Decision tree (apply in order)
1. A function prints the value it should return → M03_MISSING_RETURN.
2. A position printed/stored where a value belongs, or the reverse → M02_INDEX_VALUE.
3. A variable read before assignment → UNINITIALIZED_VAR.
4. An index far outside the array, or an array/vector too small for the input → ARRAY_BOUNDS.
5. A loop operator one too many/few → LOOP_BOUNDARY; a start/offset/`n-1` slip with the operator right → OFF_BY_ONE.
6. Values overflow `int` on large inputs while small tests pass → INT_OVERFLOW.
7. `=` in a condition → ASSIGN_VS_COMPARE.
8. A loop that cannot end because its condition variable never changes → STALE_EXIT.
9. A threshold/validation edge wrong → RANGE_CHECK.
10. Recursion with no stopping case → MISSING_BASE_CASE; loop in the wrong direction → WRONG_LOOP_DIR.
11. Otherwise OTHER_ERROR.

Give the most specific class that really explains the first failing test. Do not choose a class
just because the pattern appears somewhere in the code: it must be the cause.
