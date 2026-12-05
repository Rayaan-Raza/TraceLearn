# Brief: write one simulated student's C++ submissions

You are writing the submissions of **one** beginner C++ student working through a problem set, in
the order they would submit them. The programs will be run through a teaching tool, which tries to
work out which misconception each wrong program shows. You only write the programs and say what
mistake you meant. You never see, predict or try to match what the tool says.

## What you may read

Only the files in this folder:
- `problems_student_view.json`: the 40 problems (CP01-CP40), with statement, input and output
  format, constraints, examples and visible tests;
- `LABELS.md`: the misconception labels;
- `ANNOTATION_GUIDELINE.md`: how each label is told apart from the others. Read the definitions
  and the decision rules carefully. Your label must be the one a careful annotator would give from
  the code and its fix.

**Do not open, search or list anything outside this folder** (no repository, no other students'
files, no web). If something is unclear, decide yourself and say so in the note.

## What to write

Exactly **25 attempts**, in submission order, to `out/student_<name>.json`:

```json
{"student": "<name>", "attempts": [
  {"seq": 1, "problem": "CP05", "attempt": 1, "label": "CPP_RANGE_CHECK",
   "note": "wrote 1 <= x <= 10 like in maths",
   "code": "#include <iostream>\n...", "fixed_code": "#include <iostream>\n..."}
]}
```

- `seq` runs 1-25. `attempt` counts the tries on that problem (1, 2, ...).
- `label`: one label from `LABELS.md`, or `OTHER_ERROR`, or `CORRECT`.
- `note`: one line, in the student's terms, saying what went wrong (or "passes").
- `code`: the full program the student submits. Reads stdin and writes stdout exactly as the
  problem says.
- `fixed_code`: for a wrong attempt, the **same program with only that one mistake fixed**. It must
  pass every test. Use `null` for `CORRECT`.

## Rules for the programs

1. **Mix:** about 13 attempts with a named misconception (your quota is below), about 5
   `OTHER_ERROR` attempts, and about 7 `CORRECT` attempts.
2. **One mistake per wrong program.** Apart from that mistake, the program is right, so that the fix
   is small and the label is clear. An `OTHER_ERROR` attempt has one ordinary mistake that is none
   of the named labels.
3. **The mistake must make the program fail.** It must give a wrong answer, a crash or a hang on
   some input allowed by the constraints. Prefer mistakes that fail at least one visible test.
   Hidden tests also check edge cases, but you cannot see them. A "mistake" that never changes the
   output does not count.
4. **Write like your student.** Use their habits, naming, layout and level, and vary them. Do not
   copy the examples' style mechanically, and do not reuse one template for every problem. No
   comment may name or hint at the mistake. A beginner's comments are fine, like `// loop over
   the numbers`.
5. **Realistic order.** Move through the problems roughly as a student would. Sometimes a student
   resubmits after a failure. The next attempt on the same problem is then usually `CORRECT` (it
   counts toward the correct quota), or occasionally a different mistake. Use at least 12
   different problems.
6. **Repeated misconception:** your first-listed misconception (×3) must appear on **at least two
   different problems**, as a student who really holds it would show.
7. **Fixed later:** after its last occurrence, include at least one `CORRECT` attempt on a different
   problem where the same mistake would have been easy to make. This shows the student has learned
   it.
8. **The misconception must fit the problem.** Choose problems where your quota's misconceptions
   come up naturally, using the problem titles and statements.

## Check before you finish

From Bash run:

    wsl -e sh -c "cd <workspace> && python3 check_visible.py out/student_<name>.json"

Every `fix:` and every `CORRECT` `code:` must say `pass`. Every program must compile. For a wrong
attempt whose `code:` passes the visible tests, make sure that it really fails on some allowed
input; otherwise change the attempt. Fix and rerun until clean.

Finish with a short report: the label counts, the problems used, the repeated misconception and
where it was fixed, and any attempt whose label you were unsure about.
