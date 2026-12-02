#!/bin/bash
# Chain sequential training runs on one machine.
#
# Waits for the previous run's process to exit, then checks its log for
# the DONE marker the launcher prints only after a successful final
# save. Marker present -> launch the next run. Marker missing -> abort
# loudly and launch nothing: a crashed run never gets a successor
# launched on top of its mess.
#
# The chain ONLY waits. It never kills, restarts, or otherwise touches
# the running job.
#
# Configure via environment:
#   PREV_PID     pid of the run to wait for
#   PREV_LOG     its log file (searched for DONE_MARKER)
#   DONE_MARKER  success token the launcher prints (default: RUN_DONE)
#   NEXT_CMD     command that launches the next run
#   NEXT_LOG     where the next run's output goes
#   CHAIN_LOG    this script's own log
#   MAX_WAIT_MIN timeout in minutes (default: 720)
#
# Example:
#   PREV_PID=12345 PREV_LOG=./run1.log DONE_MARKER=RUN_DONE \
#   NEXT_CMD="python launch_template.py --model \$MODEL_A --text-data ./a.jsonl --out ./runs/a" \
#   NEXT_LOG=./run2.log CHAIN_LOG=./chain.log nohup ./chain_runs.sh &

set -u
PREV_PID="${PREV_PID:?set PREV_PID}"
PREV_LOG="${PREV_LOG:?set PREV_LOG}"
DONE_MARKER="${DONE_MARKER:-RUN_DONE}"
NEXT_CMD="${NEXT_CMD:?set NEXT_CMD}"
NEXT_LOG="${NEXT_LOG:?set NEXT_LOG}"
CHAIN_LOG="${CHAIN_LOG:-./chain.log}"
MAX_WAIT_MIN="${MAX_WAIT_MIN:-720}"

log() { echo "$(date) $*" >> "$CHAIN_LOG"; }

log "chain armed, waiting on pid $PREV_PID"
n=0
while kill -0 "$PREV_PID" 2>/dev/null; do
  sleep 60
  n=$((n + 1))
  if [ "$n" -gt "$MAX_WAIT_MIN" ]; then
    log "CHAIN_TIMEOUT after ${MAX_WAIT_MIN} min — previous run still alive, not launching"
    exit 1
  fi
done

sleep 20
if grep -a -q "$DONE_MARKER" "$PREV_LOG"; then
  log "previous run DONE clean — launching next"
  nohup bash -c "$NEXT_CMD" > "$NEXT_LOG" 2>&1 &
  log "next run launched pid $!"
else
  log "CHAIN_ABORT — previous run exited without DONE marker; next run NOT launched"
  exit 1
fi
