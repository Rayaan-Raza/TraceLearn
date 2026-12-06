"""Enumerated feature registry for schema_version 1.2 (§6, R1).

`FEATURE_BLOCKS` is the single source of truth: every feature name and type the
dataset may ever contain is listed here, and `FEATURE_SCHEMA.md` must document
exactly this set (enforced by tests/test_dataset_contracts.py).

Naming: registry keys are canonical full names `block.short_name`. In JSONL
rows features live in their nested block under the short name (§6 row shape);
in `features.csv` they flatten to the canonical full name. The `lf_inputs`
registry, the masked training variant and every doc reference use the
canonical full name.

Evolution: additive changes are allowed anytime (schema_version bump);
breaking changes only in the single post-G3 window (§6).
"""

from __future__ import annotations

SCHEMA_VERSION = "1.5"

# block -> {short_name: type}. Order = column order in features.csv.
FEATURE_BLOCKS: dict[str, dict[str, str]] = {
    "static": {
        "loc": "int",
        "sloc": "int",
        "comment_lines": "int",
        "max_indent_depth": "int",
        "function_count": "int",
        "loop_count": "int",
        "if_count": "int",
        "switch_count": "int",
        "return_count": "int",
        "array_decl_count": "int",
        "string_literal_count": "int",
        "numeric_literal_count": "int",
        "token_count": "int",
        "unique_token_ratio": "float",
        "avg_line_length": "float",
        "max_line_length": "int",
        "include_count": "int",
        "uses_stdio": "bool",
        "uses_malloc_free": "bool",
        "uses_vector": "bool",
    },
    "warnings": {
        "available": "bool",
        "total": "int",
        "unused_variable": "int",
        "unused_parameter": "int",
        "unused_but_set_variable": "int",
        "implicit_function_declaration": "int",
        "parentheses": "int",
        "maybe_uninitialized": "int",
        "uninitialized": "int",
        "array_bounds": "int",
        "return_type": "int",
        "misleading_indentation": "int",
        "stringop_overflow": "int",
        "stringop_truncation": "int",
        "format": "int",
        "char_subscripts": "int",
        "sign_compare": "int",
        "sequence_point": "int",
        "division_by_zero": "int",
        "deprecated_declarations": "int",
        "int_in_bool_context": "int",
        "infinite_recursion": "int",
        "tautological_compare": "int",
        "other": "int",
    },
    "runtime": {
        "available": "bool",
        "crashed": "bool",
        "timed_out": "bool",
        "exit_code": "int",
        "signal": "int",
        "duration_s": "float",
        "asan_error": "bool",
        "asan_heap_buffer_overflow": "bool",
        "asan_stack_buffer_overflow": "bool",
        "ubsan_error": "bool",
        "ubsan_signed_overflow": "bool",
        "stack_overflow": "bool",
        "valgrind_error": "bool",
        "valgrind_uninit_value": "bool",
    },
    "tests": {
        "available": "bool",
        "total": "int",
        "passed": "int",
        "failed": "int",
        "pass_rate": "float",
        "wrong_answer_count": "int",
        "runtime_error_count": "int",
        "timeout_count": "int",
        "first_fail_index": "int",
        "first_fail_numeric_diff": "float",
        "boundary_fail_count": "int",
    },
    "cpg": {
        "available": "bool",
        "node_count": "int",
        "edge_count": "int",
        "max_depth": "int",
        "function_count": "int",
        "loop_count": "int",
        "assign_in_condition_count": "int",
        "assign_feeds_output_count": "int",
        "unguarded_recursion_count": "int",
        "array_write_oob_count": "int",
        "use_before_init_count": "int",
        "decrement_in_loop_count": "int",
        "loop_cond_var_unassigned_count": "int",
        "comparison_count": "int",
        "ast_ref_similarity": "float",
    },
    "semantics": {
        "assign_in_cond": "int",
        "recursion": "int",
        "increment": "int",
        "decrement": "int",
        "idx_minus1": "int",
        "idx_plus1": "int",
        "if_gt": "int",
        "if_ge": "int",
        "if_lt": "int",
        "if_le": "int",
        "loop_lt": "int",
        "loop_le": "int",
        "init_zero": "int",
        "return_minus1": "int",
        "base_case": "int",
        "chained_compare": "int",
        "index_is_bound": "int",
        "scanf_no_amp": "int",
        "no_input_read": "int",
        "prompt_text": "int",
        "printf_addr_arg": "int",
        "int_div_literals": "int",
        "char_vs_string_cmp": "int",
        "empty_body_stmt": "int",
        "loop_var_reused": "int",
        "plus1_index_in_full_loop": "int",
        "minus1_index_from_zero": "int",
    },
    "context": {
        "available": "bool",
        "statement_length": "int",
        "sample_test_count": "int",
        "sample_tests_present": "bool",
        "constraints_present": "bool",
        "difficulty": "float",
        "concept_tag_count": "int",
        "cpp_submission_count": "int",
    },
    # Added in 1.2. Produced by tracelearn_features/execution.py.
    "source": {
        **{k: "int" for k in (
            "arr_fixed_n", "arr_vla_n")},
        "arr_fixed_max_log": "float",
        "arr_fixed_min_log": "float",
        **{k: "int" for k in (
            "heap_alloc", "uses_ll", "uses_long", "uses_double", "mult_ident", "mult_assign", "pow_call", "accum", "fmt_ll",
            "lp_le", "lp_lt", "lp_ge", "lp_gt", "lp_le_idx", "lp_lt_m1", "lp_s1_lt", "lp_s1_le", "lp_s0_le", "lp_idx_plus",
            "lp_idx_minus", "lp_wrong_idx", "lp_stale", "lp_desc", "read_before_write", "if_lit_cmp", "if_and", "if_or",
            "else_if", "if_strict", "if_nonstrict", "if_eq", "minus1", "plus1",
            # 1.3: how the program prints (execution.output_features)
            "out_stmts", "out_text_lits", "freopen", "uses_cerr")},
    },
    "evidence": {k: "float" for k in (
        "n", "pass_frac", "ff_frac", "ff_wrong", "fr_wrong", "ff_crash", "fr_crash", "ff_timeout", "fr_timeout",
        "ff_presentation", "fr_presentation", "tok_delta", "tok_ratio", "prefix_frac", "exp_tok_log",
        "is_prefix_of_expected", "expected_is_prefix", "is_suffix_of_expected", "expected_is_suffix", "empty_output",
        "reversed_tokens", "reversed_lines", "same_multiset", "all_deltas_pm1", "negative_where_positive", "maxd_log",
        "nd_frac", "sign_delta", "fr_pm1", "fr_neg", "fr_empty", "sa_avail", "sa_oob", "sa_stack", "sa_heap", "sa_global",
        "sa_signed", "sa_shift", "sa_div", "sa_null", "sa_so", "sa_uaf", "sa_vla", "sa_n", "sa_past_min", "sa_past_max_log",
        "sa_neg_idx", "sa_left", "sa_write", "rt_so",
        # 1.3: printing-only differences (sandbox_runner.compare.format_signals)
        "case_only", "alnum_equal", "expected_inside", "alpha_extra", "fr_fmt")},
    "repair": {
        **{f"{cls}_{kind}": "float"
           for cls in ("loop_boundary", "off_by_one", "array_bounds", "uninitialized_var", "int_overflow",
                       "missing_base_case", "assign_vs_compare", "wrong_loop_dir", "range_check")
           for kind in ("fix_first", "noreg", "fix_all", "gain", "tried")},
        "n_fix_all": "float",
        "n_fix_first": "float",
        "uninit_differs": "float",
        "uninit_zero_fixes": "float",
        # 1.4: OFF_BY_ONE fixes by edit kind; narrow repairs that pass every test
        "obo_bound": "float", "obo_index": "float", "obo_init": "float", "obo_output": "float",
        **{f"nw_{c}_all": "float" for c in ("stale_exit", "off_by_one", "range_check", "array_bounds", "wrong_loop_dir")},
    },
    # 1.4: the nearest correct program of the same problem (execution.reference_features)
    "ref": {
        "avail": "float", "sim": "float", "hunks_log": "float", "ref_ok": "float",
        "cul_n": "float", "cul_one": "float", "cul_loop_hdr": "float", "fwd_n_all": "float",
        **{f"{kind}_{c}": "float"
           for c in ("loop_boundary", "off_by_one", "array_bounds", "uninitialized_var", "assign_vs_compare",
                     "wrong_loop_dir", "range_check", "stale_exit", "other_error", "unclassified")
           for kind in ("hk", "cul")},
        **{f"fwd_{c}_{kind}": "float"
           for c in ("loop_boundary", "off_by_one", "array_bounds", "uninitialized_var", "assign_vs_compare",
                     "wrong_loop_dir", "range_check", "stale_exit", "other_error", "unclassified")
           for kind in ("first", "all")},
    },
    # 1.4: diagnostic test tags of the 40-problem bank (execution.bank_features); absent elsewhere
    "bank": {**{f"tf_m0{i}": "float" for i in range(1, 9)}, "tf_untagged": "float", "idx_val": "float", "twice": "float"},
    # 1.5: the pattern over every failing test (execution.outcome_features; PARALLEL_WORK_PLAN contract C4)
    "outcome": {k: "float" for k in (
        "fail_at_min", "fail_at_max", "fail_extreme_share", "pass_interior_fail_boundary",
        "len_delta_pm1_share", "lines_delta", "last_token_only", "first_token_only", "num_delta_pm1_all",
        "num_delta_sign", "delta_grows_with_size", "first_diff_pos_norm",
        "partial_site_loop_header", "partial_site_condition", "partial_site_index", "partial_site_init",
        "partial_site_output", "partial_fix_share", "truncated")},
}

# Canonical -W flag for every countable warnings.* feature (§6 "full warning
# enumeration"). `available`, `total` and the `other` catch-all have no flag.
WARNING_FLAG_OF: dict[str, str] = {
    "warnings.unused_variable": "-Wunused-variable",
    "warnings.unused_parameter": "-Wunused-parameter",
    "warnings.unused_but_set_variable": "-Wunused-but-set-variable",
    "warnings.implicit_function_declaration": "-Wimplicit-function-declaration",
    "warnings.parentheses": "-Wparentheses",
    "warnings.maybe_uninitialized": "-Wmaybe-uninitialized",
    "warnings.uninitialized": "-Wuninitialized",
    "warnings.array_bounds": "-Warray-bounds",
    "warnings.return_type": "-Wreturn-type",
    "warnings.misleading_indentation": "-Wmisleading-indentation",
    "warnings.stringop_overflow": "-Wstringop-overflow",
    "warnings.stringop_truncation": "-Wstringop-truncation",
    "warnings.format": "-Wformat",
    "warnings.char_subscripts": "-Wchar-subscripts",
    "warnings.sign_compare": "-Wsign-compare",
    "warnings.sequence_point": "-Wsequence-point",
    "warnings.division_by_zero": "-Wdiv-by-zero",
    "warnings.deprecated_declarations": "-Wdeprecated-declarations",
    "warnings.int_in_bool_context": "-Wint-in-bool-context",
    "warnings.infinite_recursion": "-Winfinite-recursion",
    "warnings.tautological_compare": "-Wtautological-compare",
}


def feature_names(with_types: bool = False) -> list[str] | list[tuple[str, str]]:
    """Canonical feature names in features.csv column order."""
    out: list[tuple[str, str]] = []
    for block, feats in FEATURE_BLOCKS.items():
        for short, ftype in feats.items():
            out.append((f"{block}.{short}", ftype))
    if with_types:
        return out
    return [name for name, _ in out]


def block_of(feature_name: str) -> str:
    """`static.loc` -> `static`."""
    block, _, _ = feature_name.partition(".")
    if block not in FEATURE_BLOCKS:
        raise KeyError(f"unknown feature block: {feature_name}")
    return block
