#!/bin/sh
# Paired classroom replay (docs/CLASSROOM_SIM.md): BEFORE and AFTER side by side, then AFTER rules-only.
#   sh scripts/classroom_sim/replay.sh <before checkout> <after checkout> <out dir> [--attempts=VERIFIED.json]
# Linux/WSL. Each run uses its checkout's backend, model and defaults; attempts come from this folder.
set -u
SIM=$(cd "$(dirname "$0")" && pwd)
BEFORE=$(cd "$1" && pwd); AFTER=$(cd "$2" && pwd); OUT=$3; EXTRA=${4:-}
mkdir -p "$OUT"; OUT=$(cd "$OUT" && pwd)
ATT=${EXTRA#--attempts=}; [ -n "$EXTRA" ] || ATT="$SIM/verified.json"
for C in "$AFTER" "$BEFORE"; do (cd "$C" && python3 "$SIM/warm_pch.py" "$ATT" 6) >> "$OUT/warm_pch.log" 2>&1; done
(cd "$BEFORE" && python3 "$SIM/classroom.py" before "$OUT/run_before.jsonl" $EXTRA > "$OUT/before.log" 2>&1; echo "before exit=$?" >> "$OUT/status.log") &
(cd "$AFTER" && python3 "$SIM/classroom.py" after "$OUT/run_after.jsonl" $EXTRA > "$OUT/after.log" 2>&1; echo "after exit=$?" >> "$OUT/status.log") &
wait
(cd "$AFTER" && python3 "$SIM/classroom.py" rules "$OUT/run_rules.jsonl" --rules-only $EXTRA > "$OUT/rules.log" 2>&1; echo "rules exit=$?" >> "$OUT/status.log")
echo all-done >> "$OUT/status.log"
