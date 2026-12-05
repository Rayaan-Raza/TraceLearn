# Misconception labels

| Label | Meaning |
|---|---|
| `CPP_LOOP_BOUNDARY` | Exclusive upper bound treated as inclusive |
| `M02_INDEX_VALUE` | Reports a value where a position belongs |
| `M03_MISSING_RETURN` | Prints instead of returning |
| `CPP_ARRAY_BOUNDS` | Index equal to `size()` |
| `CPP_RANGE_CHECK` | Range check as a chained comparison |
| `CPP_ASSIGN_VS_COMPARE` | Assignment used where a comparison belongs |
| `CPP_MISSING_BASE_CASE` | Recursion without progress toward base case |
| `CPP_STALE_EXIT` | Loop never updates its exit condition |
| `CPP_INT_OVERFLOW` | Integer overflow |
| `CPP_OFF_BY_ONE` | Off-by-one error |
| `CPP_UNINITIALIZED_VAR` | Uninitialized variable |
| `CPP_WRONG_LOOP_DIR` | Wrong loop direction |
| `OTHER_ERROR` | A failing program whose mistake is none of the labels above (wrong formula, misread statement, wrong output format, logic slip, ...) |
| `CORRECT` | Passes every test |
