# Labelling protocol: splitting CPP_OTHER_ERROR (output format)

You label real, failing C/C++ student submissions that the dataset currently files under
`CPP_OTHER_ERROR`. You decide whether the **first failing test** fails because of **what the
program prints** or because of **what it computes**.

Work alone. Never open another annotator's output, any `key.json`, the dataset's `labels.jsonl`,
any `.csv` or `.jsonl` under `annotations/`, any model, report or rule output. Read only your
shard file, the `statements.md` next to it, and this protocol.

## What you see per item
Item id, problem id, how many derived tests pass, the first failing test (input, expected output,
observed output with its status), and the code. Expected outputs come from accepted programs, so
they are correct. Long outputs are cut (`...[cut]`).

## Output
Write ONE JSON file (path given in your task), every item of your shard present:

    {"OF-TR0001": ["CPP_OUTPUT_FORMAT", 3, "prints 'Answer: ' before the number"],
     "OF-TR0002": ["CPP_OTHER_ERROR", 2, "wrong formula, sums instead of max"]}

`[label, confidence 1-3, note]`: 3 = certain, 2 = likely, 1 = a guess. Notes are short (under 15 words)
and say what you saw.

## The rule
Ask: **if the student fixed only how the answer is printed, and changed no computation, would the
first failing test pass?**

- Yes → `CPP_OUTPUT_FORMAT`.
- No, the computed value is wrong (or never computed) → `CPP_OTHER_ERROR`, unless the cause is one
  of the named misconceptions below.

"Only how it is printed" covers: the text, case or spelling of words (`YES` for `Yes`); spacing,
separators, line breaks; prompts or labels (`Enter n:`, `ans = `); debug or trace lines left in;
printing extra values besides the answer; the printf conversion (`%lo`, `%d` for a `long long`, `%f`
with the wrong number of decimals when the stored value is right); writing to a file
(`freopen`) or to `stderr` instead of standard output; a missing final print of a value the program
had already computed correctly.

It does not cover: a wrong formula, a wrong algorithm, a missing special case, reading the input
wrongly, solving a different problem, a value that is right only after more computation, or a
rounding error in the computation itself.

Several faults → judge the first failing test only: if a debug line comes first and the answer after
it is also wrong, removing the debug line does not make the test pass → `CPP_OTHER_ERROR`.

## Labels
| Label | When |
|---|---|
| `CPP_OUTPUT_FORMAT` | fixing only the printing passes the first failing test (see the rule) |
| `CPP_OTHER_ERROR` | a computation fault that is none of the named classes |
| one of the named classes | the first failing test is really caused by `CPP_LOOP_BOUNDARY`, `CPP_OFF_BY_ONE`, `CPP_ARRAY_BOUNDS`, `CPP_UNINITIALIZED_VAR`, `CPP_INT_OVERFLOW`, `CPP_MISSING_BASE_CASE`, `CPP_ASSIGN_VS_COMPARE`, `CPP_WRONG_LOOP_DIR`, `CPP_RANGE_CHECK` or `CPP_STALE_EXIT` (definitions: `ANNOTATION_GUIDELINE.md`); use these only when clearly so |
| `UNCERTAIN` | you cannot tell from what is shown (confidence 1) |

## Decision steps
1. Compare the observed with the expected output. Is the expected answer visible in the observed
   output, apart from text, case, spacing, separators or extra lines? If so, and those are the only
   difference → `CPP_OUTPUT_FORMAT`.
2. Observed output empty: does the code print the answer to a file, to `stderr`, or never print a
   value it computed correctly? → `CPP_OUTPUT_FORMAT`. Crashes, or never computes it → not format.
3. Observed numbers differ from expected: is it only the printf conversion (octal, truncated type,
   wrong decimals of a correct stored value)? → `CPP_OUTPUT_FORMAT`. Otherwise go on.
4. Otherwise decide the computation fault: a named class if it clearly is one, else `CPP_OTHER_ERROR`.
