#!/bin/bash
# Test double for the vastai CLI, for dry-running vast_run.sh WITHOUT SPENDING.
#
# Usage:
#   mkdir -p /tmp/mockbin && cp scripts/gpu_helpers/mock_vastai.sh /tmp/mockbin/vastai
#   chmod +x /tmp/mockbin/vastai
#   cp <real offers json> /tmp/mock_offers.json
#   PATH="/tmp/mockbin:$PATH" TABPFN_TOKEN=pk_dummy \
#       bash scripts/gpu_helpers/vast_run.sh --yes --arms B_in_domain
#
# WHY THIS FILE EXISTS: a dry run that silently invokes the real CLI is worse
# than no dry run. Getting this wrong once created three real instances and the
# destroy hung on its confirmation prompt, leaving them billing (~$0.13).
# Two properties make it safe:
#   1. The interlock below refuses to run unless the resolved vastai IS this
#      file. vast_run.sh used to prepend the real CLI's directory to PATH
#      unconditionally, which shadowed any double; it now only extends PATH
#      when vastai is not already resolvable.
#   2. vast_run.sh must pass -y to `destroy instance`, or the trap aborts at the
#      prompt and leaks the instance.
set -uo pipefail

SELF="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$(basename "${BASH_SOURCE[0]}")"
RESOLVED="$(command -v vastai 2>/dev/null || true)"
if [ "$RESOLVED" != "$SELF" ]; then
    echo "[mock] REFUSING: 'vastai' resolves to '$RESOLVED', not this mock ('$SELF')." >&2
    echo "[mock] A dry run that silently calls the real CLI can create real, billing instances." >&2
    exit 99
fi

mkdir -p /tmp/mockstate

# Paths are overridable so a test can isolate itself from the real /tmp fixtures.
MOCK_OFFERS_FILE="${MOCK_OFFERS:-/tmp/mock_offers.json}"
MOCK_STATE_DIR="${MOCK_STATE_DIR:-/tmp/mockstate}"

case "${1:-} ${2:-}" in
  "show user")        echo "{\"credit\": ${MOCK_CREDIT:-10.0}, \"balance\": 0, \"total_spend\": 0.0}" ;;
  "show instances")
      # A sibling from a concurrent launch (#423): the label the leak preflight looks for.
      if [ "${MOCK_SIBLINGS:-0}" = "1" ]; then
          echo '[{"id": 59177811, "label": "tabpfn-pilot-sibling", "actual_status": "running", "gpu_name": "RTX 4090", "dph_total": 0.44}]'
      else
          echo '[]'
      fi
      ;;
  "show ssh-keys")    echo '[]' ;;
  "search offers")    cat "$MOCK_OFFERS_FILE" 2>/dev/null || echo '[]' ;;
  "create ssh-key")   echo "Failed with error 400: Team SSH keys are not supported." ;;
  "create instance")
      # Record the create so a test can assert what was requested, not just that
      # something happened.
      # Snapshot the lease record first: the proof is that it existed before this create
      # call was recorded (#325).
      if [ -n "${MOCK_LEASE_DIR:-}" ]; then
          lease_file="$(ls -1 "$MOCK_LEASE_DIR"/*.json 2>/dev/null | head -1)"
          if [ -n "$lease_file" ]; then
              cp "$lease_file" "$MOCK_STATE_DIR/lease_at_create.json"
          fi
      fi
      create_attempts=$(( $(cat "$MOCK_STATE_DIR/create_attempts" 2>/dev/null || echo 0) + 1 ))
      printf '%s\n' "$create_attempts" > "$MOCK_STATE_DIR/create_attempts"
      instance_id="${MOCK_INSTANCE_ID:-12345678}"
      if [ -n "${MOCK_INSTANCE_ID_SEQ:-}" ]; then
          IFS=',' read -ra IDS <<< "$MOCK_INSTANCE_ID_SEQ"
          idx=$((create_attempts - 1))
          instance_id="${IDS[$idx]:-$instance_id}"
      fi
      echo "{\"success\": true, \"new_contract\": $instance_id}"
      printf '%s\n' "$instance_id" >> "$MOCK_STATE_DIR/created.txt"
      # Capture the generated onstart payload as well. vast_run.sh deletes it on
      # every exit path (it carries the licence token), so `create` is the only
      # moment it exists -- which made "what environment does the box actually
      # get?" unassertable at $0 until #263. The token line is REDACTED, so a test
      # run cannot leave a live secret behind in the state directory.
      _prev=""
      for _a in "$@"; do
          if [ "$_prev" = "--onstart" ] && [ -f "$_a" ]; then
              sed 's/^export TABPFN_TOKEN=.*/export TABPFN_TOKEN=REDACTED/' "$_a" \
                  > "$MOCK_STATE_DIR/onstart.sh"
          fi
          _prev="$_a"
      done
      ;;
  "show instance")
      # MOCK_SEQUENCE: comma-separated statuses consumed one per call, so a test
      # can reproduce the real provisioning order (unknown -> loading -> running).
      # MOCK_STATUS forces a single constant state. Add MOCK_DELAY to make the
      # grace period elapse quickly.
      if [ -n "${MOCK_SEQUENCE:-}" ]; then
          CNT_F="${MOCK_SEQ_FILE:-/tmp/mock_seq_count}"
          [ -n "${MOCK_DELAY:-}" ] && sleep "$MOCK_DELAY"
          n=$(cat "$CNT_F" 2>/dev/null || echo 0)
          IFS=',' read -ra SEQ <<< "$MOCK_SEQUENCE"
          idx=$n
          [ "$idx" -ge "${#SEQ[@]}" ] && idx=$(( ${#SEQ[@]} - 1 ))
          st="${SEQ[$idx]}"
          echo $(( n + 1 )) > "$CNT_F"
          echo "{\"actual_status\": \"$st\", \"ssh_host\": \"203.0.113.9\", \"ssh_port\": 41234, \"gpu_name\": \"RTX A6000\", \"dph_total\": 0.469, \"gpu_ram\": 49140, \"cpu_ram\": 128000, \"reliability\": 0.9951, \"cuda_max_good\": 13.0, \"intended_status\": \"running\", \"machine_id\": ${MOCK_MACHINE_ID:-424242}, \"host_id\": 909090, \"gpu_util\": ${MOCK_GPU_UTIL:-0}}"
      elif [ -n "${MOCK_STATUS:-}" ]; then
          # ONE LINE, deliberately. This was previously split across three
          # adjacent double-quoted strings, which bash does NOT concatenate: the
          # newlines ended the command, so lines 2-3 were executed as commands
          # ("command not found") and only a truncated fragment of JSON reached
          # stdout. Callers run with 2>/dev/null, so the noise vanished and the
          # parse failed silently -- every field came back empty, which made the
          # runner report status=unknown forever. That is why a terminal-state
          # test appeared to pass: it was hitting the unknown-grace-timeout path,
          # not the 'exited' path it claimed to exercise.
          #
          # intended_status and machine_id are emitted because the runner now
          # DEPENDS on them: intended_status drives the early abort, machine_id is
          # what a retry excludes. A mock missing them silently disables both.
          show_attempt=$(cat "$MOCK_STATE_DIR/create_attempts" 2>/dev/null || echo 1)
          show_status="${MOCK_STATUS}"
          show_intended="${MOCK_INTENDED:-running}"
          if [ -n "${MOCK_STATUS_SEQ:-}" ]; then
              IFS=',' read -ra SSTATES <<< "$MOCK_STATUS_SEQ"
              show_status="${SSTATES[$((show_attempt - 1))]:-$show_status}"
          fi
          if [ -n "${MOCK_INTENDED_SEQ:-}" ]; then
              IFS=',' read -ra SINTENDED <<< "$MOCK_INTENDED_SEQ"
              show_intended="${SINTENDED[$((show_attempt - 1))]:-$show_intended}"
          fi
          echo "{\"actual_status\": \"$show_status\", \"gpu_name\": \"RTX A6000\", \"dph_total\": 0.469, \"gpu_ram\": 49140, \"cpu_ram\": 128000, \"reliability\": 0.9951, \"cuda_max_good\": 13.0, \"intended_status\": \"$show_intended\", \"machine_id\": ${MOCK_MACHINE_ID:-424242}, \"host_id\": 909090, \"gpu_util\": ${MOCK_GPU_UTIL:-0}}"
      else
          cat <<'JSON'
{"actual_status": "running", "ssh_host": "203.0.113.9", "ssh_port": 41234,
 "gpu_name": "RTX A6000", "dph_total": 0.469, "gpu_ram": 49140,
 "cpu_ram": 128000, "reliability": 0.9951, "cuda_max_good": 13.0,
 "intended_status": "running", "machine_id": 424242, "host_id": 909090, "gpu_util": ${MOCK_GPU_UTIL:-0}}
JSON
      fi
      ;;
  "reboot instance")
      # The lifecycle channel #568 relies on: a restart re-runs the launch's onstart against the
      # same disk. Recorded so a test can prove the re-emit path rebooted the KEPT box exactly once.
      n=$(cat "$MOCK_STATE_DIR/reboot_attempts" 2>/dev/null || echo 0)
      n=$(( n + 1 ))
      printf '%s\n' "$n" > "$MOCK_STATE_DIR/reboot_attempts"
      echo "Rebooting instance $3."
      ;;
  "destroy instance")
      # MOCK_DESTROY_FAIL_ONCE makes the first destroy fail, so a test can prove the
      # failed path keeps the id and the next attempt can still succeed (#325).
      attempts_file="$MOCK_STATE_DIR/destroy_attempts"
      attempts=$(cat "$attempts_file" 2>/dev/null || echo 0)
      attempts=$((attempts + 1))
      printf '%s\n' "$attempts" > "$attempts_file"
      if [ -n "${MOCK_DESTROY_FAIL_ALWAYS:-}" ] || \
         { [ -n "${MOCK_DESTROY_FAIL_ONCE:-}" ] && [ "$attempts" -eq 1 ]; }; then
          echo "mock: destroy failed" >&2
          exit 1
      fi
      echo "destroying instance $3."
      # Record the teardown. The acceptance test for PR-8 is that the destroy FIRED
      # -- a mock that only prints cannot prove the trap ran.
      printf '%s\n' "$3" >> "$MOCK_STATE_DIR/destroyed.txt"
      ;;
  "logs "*)
      # NOTE the trailing space: the dispatch is `case "$1 $2"`, so a bare
      # `"logs")` never matches `vastai logs <id> --tail N` and the branch is dead
      # -- which left the runner polling until its 60-minute ceiling.
      # The runner reads the LOG, not `execute`: `vastai execute` only runs
      # ls/rm/du, so it can neither launch a script nor read a file.
      # The launch's checkout vanishing mid-run was real on 2026-11-21 (#701).
      log_reads=$(cat "$MOCK_STATE_DIR/log_reads" 2>/dev/null || echo 0)
      log_reads=$(( log_reads + 1 ))
      printf '%s\n' "$log_reads" > "$MOCK_STATE_DIR/log_reads"
      if [ -n "${MOCK_DELETE_ON_LOG:-}" ]; then
          rm -f "$MOCK_DELETE_ON_LOG" 2>/dev/null || true
      fi
      # A box that hangs with no marker at all: the measured `git clone` stall (#701/#433).
      if [ "${MOCK_CLONE_HANG:-0}" = "1" ]; then
          echo "Cloning into '/workspace/tfm'..."
          exit 0
      fi
      # A box whose log stops advancing AFTER its first marker (#433): the first call grows, the
      # rest are byte-identical.
      if [ "${MOCK_STALL:-0}" = "1" ]; then
          if [ -f "$MOCK_STATE_DIR/stalled_once" ]; then
              echo "########## FAIRTEST primary severity_french ##########"
              echo "waiting..."
              exit 0
          fi
          touch "$MOCK_STATE_DIR/stalled_once"
          echo "########## FAIRTEST primary severity_french ##########"
          [ "${MOCK_STALL_WITH_EMIT:-0}" = "1" ] && \
              echo "########## EMIT severity_french (20261227T000000Z) ##########"
          echo "fitting..."
          exit 0
      fi
      echo "########## GPU check ##########"
      echo "  torch 2.7.0+cu128 | NVIDIA RTX A6000"
      echo "########## PREFLIGHT OK ##########"
      echo "########## ARM A_raw ##########"
      echo "    A_raw... logloss=0.2080 ROC=0.7679 ECE=0.0310 (21.0s)"
      echo "########## ARM B_in_domain ##########"
      echo "    B_in_domain... logloss=0.2050 ROC=0.7701 ECE=0.0288 (18.2s)"
      echo "########## AGGREGATE ##########"
      echo "PILOT RESULTS SUMMARY"
      echo "########## ARTIFACTS ##########"
      # DELEGATE TO THE REAL EMITTER. This branch previously emitted its own markers
      # (__ARTIFACTS_B64_BEGIN__/END__), which the verifier does not look for -- so
      # the mock happily validated a wire format that no longer existed. Calling the
      # real script means the mock cannot drift from what the box actually does.
      # A mock that invents its own format is how a transport that cannot exist got
      # validated once already.
      EMITTER="${MOCK_EMITTER:-scripts/gpu_helpers/emit_artifacts.sh}"
      TREE="${MOCK_OUTPUT_TREE:-$MOCK_STATE_DIR/finetune/pilot}"
      reboots=$(cat "$MOCK_STATE_DIR/reboot_attempts" 2>/dev/null || echo 0)
      # The bootstrap states, per sealed capture, that it has something to send (#568) -- and says
      # how many it sealed, which is the count the re-emit driver hands to the verifier: A re-emit
      # refuses without payload evidence, so the mock has to be able to produce the markers, to
      # withhold them, and to produce them only AFTER the reboot (the tail of a real box's log is
      # chunk lines with the markers long gone).
      marker_mode="${MOCK_EMIT_MARKERS:-0}"
      if [ "${MOCK_MID_EMIT:-0}" = "1" ]; then
          marker_mode=1
      fi
      if [ "${MOCK_MARKERS_AFTER_REBOOT:-0}" = "1" ]; then
          [ "$reboots" -ge 1 ] && marker_mode=1
      fi
      marker_count=0
      for marker_tree in "$TREE"/*/; do
          [ -d "$marker_tree" ] || continue
          marker_count=$(( marker_count + 1 ))
      done
      show_markers=1
      if [ "$marker_mode" != "1" ] || [ "${MOCK_SCROLLED_HEAD:-0}" = "1" ]; then
          show_markers=0
      fi
      if [ "${MOCK_JOIN_MARKERS_SCROLL:-0}" = "1" ] && [ "$log_reads" -gt 1 ]; then
          show_markers=0
      fi
      if [ "$show_markers" = "1" ]; then
          # A boot marker advances on REBOOT only: frozen across reads within a boot so an idle
          # box looks idle to the content-cksum probe, and newer after a restart so the driver
          # can tell this boot's PARTIAL from a previous boot's in the accumulated log.
          base=$(cat "$MOCK_STATE_DIR/check_base" 2>/dev/null || echo "")
          if [ -z "$base" ]; then
              base="${MOCK_REEMIT_BASE:-$(date -u +%s)}"
              printf '%s\n' "$base" > "$MOCK_STATE_DIR/check_base"
          fi
          echo "########## REEMIT CHECK $(( base + reboots )) ${MOCK_RUN_STAMP:-mock} ##########"
          for marker_tree in "$TREE"/*/; do
              [ -d "$marker_tree" ] || continue
              echo "########## EMIT $(basename "$marker_tree") ($(basename "$marker_tree")) ##########"
          done
          if [ "${MOCK_FITTING:-0}" != "1" ]; then
              echo "########## REEMIT: $marker_count sealed capture(s) for launch ${MOCK_RUN_STAMP:-mock} -- no fit ##########"
          fi
      fi
      padding_lines="${MOCK_LOG_PADDING_LINES:-0}"
      if [ "$padding_lines" -gt 0 ]; then
          pad_i=1
          while [ "$pad_i" -le "$padding_lines" ]; do
              printf 'padding-%05d %0185s\n' "$pad_i" ""
              pad_i=$(( pad_i + 1 ))
          done
      fi
      # A PARTIAL line from BEFORE the reboot: the accumulated log keeps it, and treating it as
      # this boot's answer would destroy a box that is re-emitting correctly.
      if [ "${MOCK_STALE_PARTIAL:-0}" = "1" ] && [ "$reboots" -eq 0 ]; then
          echo "########## PARTIAL: 3 of 4 capture(s) sealed for this launch ##########"
      fi
      if [ "${MOCK_FITTING:-0}" = "1" ]; then
          # The shape of an old box (or a partly-sealed one) taking the normal path after a restart.
          echo "--- installing deps (stub pins) ---"
      fi
      if [ "${MOCK_MID_EMIT:-0}" = "1" ]; then
          # A re-emit already in progress: the window advances on every read, so the driver's
          # content probe sees a live emission and joins instead of rebooting.
          ticks=$(cat "$MOCK_STATE_DIR/emit_ticks" 2>/dev/null || echo 0)
          ticks=$(( ticks + 1 ))
          printf '%s\n' "$ticks" > "$MOCK_STATE_DIR/emit_ticks"
          echo "########## REEMIT PASS $ticks: still emitting chunks ##########"
      fi
      if [ -f "$EMITTER" ] && [ "${MOCK_NO_PAYLOAD:-0}" = "1" ]; then
          # A launch whose fits failed emitted nothing: the log carries no payload at all.
          :
      elif [ -f "$EMITTER" ]; then
          # The container log is not regenerated on every read: snapshot this boot's emission
          # once so an idle box's window is byte-identical across polls (the gzip header carries
          # the current second, which would otherwise look like an advancing transfer).
          EMIT_CACHE="$MOCK_STATE_DIR/emission_${reboots}.log"
          emit_reemit_sealed=""
          if [ "$marker_mode" = "1" ] && [ "${MOCK_NO_HEARTBEATS:-0}" != "1" ]; then
              emit_reemit_sealed="$marker_count"
          fi
          if [ ! -s "$EMIT_CACHE" ]; then
              {
                  if [ "${MOCK_PER_TARGET:-0}" = "1" ]; then
                      # The primary fair test emits ONE payload per target, chunked (#564). Mirror the
                      # real bootstrap: one emit per subdirectory, each naming its own payload, so a
                      # launcher that merges chunks by payload id is tested rather than assumed.
                      for target_tree in "$TREE"/*/; do
                          [ -d "$target_tree" ] || continue
                          PAYLOAD_ID="$(basename "$target_tree")" \
                              TFM_REEMIT_SEALED="$emit_reemit_sealed" \
                              TFM_REEMIT_STAMP="${MOCK_RUN_STAMP:-mock}" \
                              TFM_CHUNK_LINES="${TFM_CHUNK_LINES:-1500}" \
                              TFM_CHUNK_PAUSE="${TFM_CHUNK_PAUSE:-20}" \
                              bash "$EMITTER" "$target_tree"
                      done
                  else
                      TFM_REEMIT_SEALED="$emit_reemit_sealed" \
                          TFM_REEMIT_STAMP="${MOCK_RUN_STAMP:-mock}" \
                          bash "$EMITTER" "$TREE"
                  fi
              } > "$EMIT_CACHE"
          fi
          cat "$EMIT_CACHE"
      else
          echo "[mock] WARNING: emitter not found at '$EMITTER' -- emitting an empty payload" >&2
          echo "__ARTIFACTS_INFO__ bytes=0 sha256=- lines=0 files=0"
          echo "__ARTIFACTS_BEGIN__"
          echo "__ARTIFACTS_END__"
      fi
      # The terminal result marker the launcher parses (#425). Defaults to a clean run; a test
      # overrides it to model a refused/failed bootstrap, or sets MOCK_NO_RESULT=1 to omit it
      # and prove the launcher fails closed.
      if [ "${MOCK_NO_RESULT:-0}" != "1" ]; then
          if [ "${MOCK_RESULT_TWICE:-0}" = "1" ]; then
              echo "########## BOOTSTRAP RESULT outcome=failed rc=1 reason=earlier failure ##########"
          fi
          echo "########## BOOTSTRAP RESULT outcome=${MOCK_BOOTSTRAP_OUTCOME:-ran} rc=${MOCK_BOOTSTRAP_RC:-0} reason=${MOCK_BOOTSTRAP_REASON:-completed} ##########"
      fi
      echo "BOOTSTRAP FINISHED"
      ;;
  "execute "*)
      # MODEL THE REAL CONSTRAINT. A previous mock accepted any shell command, so it
      # happily validated a transport that cannot exist -- and the real instance
      # answered "Failed with error 400: Invalid command given." Only ls/rm/du are
      # accepted by the real endpoint; anything else must fail here too.
      case "${3:-}" in
          ls|ls\ *|rm\ *|du|du\ *) echo "[mock] (ls/rm/du output)" ;;
          *) echo "Failed with error 400: Invalid command given." ;;
      esac
      ;;
  *)
      echo "[mock vastai] unhandled: $*" >&2 ;;
esac
