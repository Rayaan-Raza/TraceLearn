# Brief: label failing C++ programs, blind

`blind_items.json` (this folder) holds failing student programs. Each item has an `id`, the
`problem` id, the submitted `code` and `fixed_code`: the same program with its one mistake fixed.
The fixed version passes every test. Your job: give each item **one label** for the mistake that
the difference between `code` and `fixed_code` shows.

## What you may read

Only:
- this folder;
- `../LABELS.md`: the labels;
- `../ANNOTATION_GUIDELINE.md`: the definitions and the decision procedure. Apply its numbered
  steps in order. Its rule tables decide close calls, for example one past the end against far
  past the end.
- `../problems_student_view.json`: the problem statements, constraints and visible tests.

Read nothing else: not `../out/`, no repository files, no other notes. You do not know who wrote
the programs or what they meant. Decide from the code, the fix and the problem only.

## How

For each item:
1. Diff `code` against `fixed_code` to find the mistake.
2. Read the problem to see what the program should do. You may compile and run either version on
   the visible tests or on your own inputs:

       wsl -e sh -c "cd <workspace>/blind && g++ -std=c++17 -O2 a.cpp -o a && echo '5' | ./a"

3. Apply the guideline's steps and pick exactly one of:
   - `CPP_LOOP_BOUNDARY`, `M02_INDEX_VALUE`, `M03_MISSING_RETURN`, `CPP_ARRAY_BOUNDS`,
     `CPP_RANGE_CHECK`, `CPP_ASSIGN_VS_COMPARE`, `CPP_MISSING_BASE_CASE`, `CPP_STALE_EXIT`,
     `CPP_INT_OVERFLOW`, `CPP_OFF_BY_ONE`, `CPP_UNINITIALIZED_VAR`, `CPP_WRONG_LOOP_DIR`;
   - `OTHER_ERROR`, when the mistake is real but none of these;
   - `UNCERTAIN`, when you truly cannot tell.

## Output

Write `blind_labels.json` in this folder: one JSON object `{"<id>": "<LABEL>", ...}` covering every
item. Then report the label counts and the items you found hardest, with one line on each.
