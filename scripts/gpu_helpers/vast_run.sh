#!/bin/bash
# End-to-end pilot run on Vast.ai: pick offer -> create -> bootstrap -> pull -> destroy.
#
#   bash scripts/gpu_helpers/vast_run.sh [options]
#
# Options:
#   --offer-id N     use a specific offer (skips selection); the offer's CUDA ceiling is read
#                    from the live offer list, or taken from CUDA=<host cuda> when set
#   --query 'Q'      extra offer search filters
#   --pick HOW       value | cheapest | fastest      (default: value = dlperf/$)
#   --max-dph N      hard price ceiling in $/hr      (default 0.60)
#   --poll-minutes N how long to wait for the box to finish (default 40); a DURATION, not a poll
#                    count, and for --fairtest primary the frame estimate refuses a short one
#   --stall-minutes N release a box that stops working after its first marker (default 15; 0 off)
#   --boot-minutes N release a box with no bootstrap marker at all (default 30; 0 off)
#   --estimate-sec-per-seed N
#                    the per-seed runtime used by the pre-flight check (default 90)
#   --min-vram N     minimum VRAM in GB              (default 23)
#   --gpu-allow L    comma list of allowed gpu_name  (default: modern-only list)
#   --disk N         local disk GB                   (default 60)
#   --experiment ID  run the experiment declared in experiments.toml (#238); the
#                    declaration owns the dataset, arms, seed, folds, sizes and config
#   --arms LIST      arms to run, or the subset of a declared experiment  (default all four)
#   --dataset NAME   run ONE dataset only            (default: all registered)
#   --train-size N   training rows (default 2000)    -- the row cap is ours, not the model's
#   --test-size N    test rows     (default 1000)    TabPFN-2.5 documents support for 50,000 samples
#   --seeds LIST     seeds to run, comma-separated  (default: the runner's DEFAULT_SEED)
#   --benchmark MODE run a benchmark instead of arms; `regressor-fit` times one fine-tune
#                    (10,000 rows x 30 epochs) and returns its record (#528)
#   --fairtest MODE  run a fair-test step instead of arms; `gate` runs the resolution gate,
#                    `primary` runs the registered pair WITH its captures (chunked transfer, #564)
#                    and returns the per-target MDE summary (#555); `reemit` attaches to a KEPT
#                    instance (`--instance ID`) and re-sends its captures without re-fitting (#568)
#   --instance ID    the kept instance `--fairtest reemit` attaches to; ignored elsewhere
#   --image NAME     override the docker image
#   --transport T    execute | ssh                   (default: execute)
#   --keep           do NOT destroy on exit
#   --keep-fitting   with --fairtest reemit: if the box starts fitting instead of re-emitting,
#                    leave it running (default: destroy it, so a paid re-fit does not bill on)
#   --yes            skip the confirmation prompt
#
# WHY `execute` AND NOT SSH: this account is in a TEAM context, and Vast
# refuses account-level SSH keys there --
#   "Team SSH keys are not supported. SSH keys can only be created in personal
#    context."
# `vastai execute <id> '<cmd>'` runs commands over the API, so it needs no
# registered key at all. SSH is kept as an opt-in for when a key exists.
#
# WHY AN ARCHITECTURE WHITELIST: ranking purely by dlperf/$ favours ancient
# cheap GPUs. `cheapest` selected a Tesla V100; Volta/sm_70 is dropped by
# recent PyTorch builds, so the run would fail after the instance was paid for.
#
# Cost safety: a trap destroys the instance on ANY exit unless --keep.

set -uo pipefail

# Temp files below ($LAUNCH_TMP/*.json, $RUN_OUT, artifacts) are created
# world-readable by default. This run handles a licence token and experiment data, so
# keep everything owner-only. The token itself is never written to disk here -- it is
# only ever exported into the remote command.
umask 077

# Only add the uv-tool location if vastai is not already resolvable. Prepending
# unconditionally shadows any test double, which meant a mocked test run
# invoked the REAL CLI and created real, billing instances.
command -v vastai >/dev/null 2>&1 || \
    export PATH="$HOME/.local/share/uv/tools/vastai/bin:$PATH"
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
# Where run records, the ledger and returned artifacts are written. Overridable via
# VAST_OUTDIR so a mock/dry run can be isolated from a real one instead of writing
# into the working tree (PR-8).
OUTDIR="${VAST_OUTDIR:-$REPO_DIR/outputs/gpu-pilot}"

# The lease owns the record and the release (#325). One interface for the trap and the
# retry path; sourced, not executed.
# shellcheck source=lease.sh
. "$REPO_DIR/scripts/gpu_helpers/lease.sh"
# The poll-window arithmetic is shared with batch_run.sh (#430) so the harness's pre-spend
# refusal and this launcher's refusal cannot disagree about what fits.
# shellcheck source=fit_guard.sh
. "$REPO_DIR/scripts/gpu_helpers/fit_guard.sh"

DEFAULT_QUERY='num_gpus=1 gpu_ram>=23 cpu_ram>=32 disk_space>=60 reliability>=0.98 inet_down>200 dph<0.80'
# Ampere / Ada / Hopper only. Deliberately excludes Volta (V100), Pascal
# (P40/P100) and Turing (T4, Q RTX 8000), whose kernels recent PyTorch
# builds no longer ship. RTX 5090 (Blackwell) excluded too: it needs
# CUDA 12.8+, which pins the image choice more tightly than is worth it.
DEFAULT_ALLOW='RTX 3090,RTX 3090 Ti,RTX 4090,RTX 4090D,RTX 6000Ada,A5000,A6000,A100 PCIE,A100 SXM4,A100 SXM,L40S,RTX PRO 4000,RTX PRO 5000'

OFFER_ID=""
QUERY="$DEFAULT_QUERY"
PICK="value"
MAX_DPH="0.60"
MIN_VRAM="23"
GPU_ALLOW="$DEFAULT_ALLOW"
DISK=60
ARMS="${ARMS:-}"  # empty: the bootstrap defaults (or the declaration names them, #238)
# Empty = every registered dataset (the R1 behaviour). A name = that one dataset, which is what a
# single-dataset experiment needs: without this the flow silently ran all four, at four times the
# price, and a plan that specifies one dataset could not be executed as written.
EXPERIMENT="${EXPERIMENT:-}"
DATASET="${DATASET:-}"
# Row sizes are passed through rather than defaulted here: the runner owns DEFAULT values, and the box
# must record the sizes it actually used. Changing them changes the split fingerprints, so a run at new
# sizes is a NEW baseline, not comparable to earlier runs at 2,000 rows.
TRAIN_SIZE="${TRAIN_SIZE:-}"
TEST_SIZE="${TEST_SIZE:-}"
# Seeds are passed through rather than defaulted here, for the same reason as the row sizes:
# the runner owns DEFAULT_SEED, and a replication must record the seed it ACTUALLY used --
# a launcher-side default would silently override the runner's and make the record disagree
# with the science. This was unreachable before #263: run_pilot.py has taken --seeds since it
# existed, but nothing in the paid-run path forwarded it, so a two-seed replication (Stage 1
# of the funded design) could not be launched at all. The value is the runner's own format, a
# comma-separated list -- passed through verbatim, so `--seeds 42,43` stays two seeds.
SEEDS="${SEEDS:-}"
SEEDS_GIVEN=0
# A benchmark MODE instead of the pilot's arms (#528). The mode owns the frame (one fit at
# 10,000 rows x 30 epochs of freMTPL2freq:ClaimNb), so it is mutually exclusive with the
# arm/dataset/size/seed options -- refused below rather than silently ignored (#450).
BENCHMARK="${BENCHMARK:-}"
# A fair-test mode instead of arms/benchmark (#555). `gate` runs the resolution gate — the raw Arm
# on five folds of the four targets — and returns only the per-target MDE summary.
FAIRTEST="${FAIRTEST:-}"
IMAGE=""
TRANSPORT="onstart"
KEEP=0
KEEP_FITTING=0
ASSUME_YES=0
# The kept instance a `--fairtest reemit` iteration attaches to (#568). Empty for every launch;
# re-emit creates nothing, so it is the one mode that has no offer and no lease.
INSTANCE_ARG=""
# Bounded retry across hosts. Provisioning failures are HOST-specific (one came up
# with intended_status=stopped; another's image pull never advanced), and the offer
# ranking is stable -- so without an exclusion list a retry lands on the same broken
# host and pays to rediscover it. A failed attempt costs roughly $0.01-0.08 in
# storage and provisioning, which is worth spending to rescue a session, but not
# without a hard bound. MAX_ATTEMPTS counts TOTAL attempts: 2 means one retry.
MAX_ATTEMPTS="${MAX_ATTEMPTS:-2}"
# How long the launcher waits for the box to report completion. Exceeding this used to be
# unrecoverable: the poll gave up, the EXIT trap destroyed the instance, and the payload --
# which the box emits only at the end -- was never shipped. A thirty-seed batch took 46 min
# against a 40 min ceiling and lost $0.21 and 46 minutes of compute (2026-11-04).
POLL_MINUTES="${POLL_MINUTES:-40}"
POLL_MINUTES_GIVEN=0
POLL_TIMEOUT="${POLL_TIMEOUT:-45}"
# How many log lines one poll asks for. MEASURED 2026-11-12 on a ~45,000-line log: `--tail 8000`
# answers in 4 s and `--tail 10000` in 5 s, while 12000, 16000 and the old default 20000 all fail
# with "Result not ready after 9.0s" -- the CLI gives the API nine seconds and no more. A payload
# is 40,000+ lines, so the window is the transport's hard ceiling, not a tuning knob.
POLL_TAIL="${POLL_TAIL:-}"
POLL_TIMEOUTS=0
# Per-seed wall clock, for the pre-flight refusal below. Deliberately blunt and overridable:
# the cost of a wrong estimate in one direction is a refusal a human must re-issue, and in
# the other it is a silently discarded batch.
# Measured on eudirectlapse at 10,000 rows, two arms, on an RTX PRO 4000: A_raw ~6s + B_ft30
# ~158s, so ~164s per seed. Earlier defaults (90, then 110) came from dividing a truncated run's
# elapsed time by its seed count -- both optimistic, which is the direction that loses a batch.
#
# This figure is device-dependent by a factor of five: the same batch on an RTX 3090 ran B_ft30
# at 753-837s per seed. `--pick value` optimises dlperf/$, which does not predict this workload's
# per-seed time, so pin `--gpu-allow` to a class whose timing has been measured.
EST_SEC_PER_SEED="${EST_SEC_PER_SEED:-170}"
# Instance-running to arms-starting is not free: image pull, dependency install and the gated
# weight fetch. Measured on 2026-11-04 across four concurrent launches: three took ~3 min and one
# took ~15, and the poll window opens before any of it happens. 180s was the optimistic case; this
# is the observed slow one, because an optimistic allowance is the direction that loses a batch.
BOOT_EST_SECONDS="${BOOT_EST_SECONDS:-900}"
ATTEMPT="${ATTEMPT:-1}"
EXCLUDE_MACHINES="${EXCLUDE_MACHINES:-}"
SELF="$0"
# Captured BEFORE the parse loop shifts "$@", so a retry can re-exec with the
# user's original arguments rather than the leftovers.
ORIG_ARGS=("$@")

while [ $# -gt 0 ]; do
    case "$1" in
        --offer-id)  OFFER_ID="$2"; shift 2 ;;
        --query)     QUERY="$2"; shift 2 ;;
        --pick)      PICK="$2"; shift 2 ;;
        --max-dph)   MAX_DPH="$2"; shift 2 ;;
        --min-vram)  MIN_VRAM="$2"; shift 2 ;;
        --gpu-allow) GPU_ALLOW="$2"; shift 2 ;;
        --disk)      DISK="$2"; shift 2 ;;
        --experiment) EXPERIMENT="$2"; shift 2 ;;
        --arms)      ARMS="$2"; shift 2 ;;
        --dataset)   DATASET="$2"; shift 2 ;;
        --train-size) TRAIN_SIZE="$2"; shift 2 ;;
        --test-size)  TEST_SIZE="$2"; shift 2 ;;
        --seeds)      SEEDS="$2"; SEEDS_GIVEN=1; shift 2 ;;
        --benchmark)  BENCHMARK="$2"; shift 2 ;;
        --fairtest)   FAIRTEST="$2"; shift 2 ;;
        --instance)   INSTANCE_ARG="$2"; shift 2 ;;
        --image)     IMAGE="$2"; shift 2 ;;
        --transport) TRANSPORT="$2"; shift 2 ;;
        --max-attempts) MAX_ATTEMPTS="$2"; shift 2 ;;
        --poll-minutes) POLL_MINUTES="$2"; POLL_MINUTES_GIVEN=1; shift 2 ;;
        --stall-minutes) STALL_MINUTES="$2"; shift 2 ;;
        --boot-minutes) BOOT_MINUTES="$2"; shift 2 ;;
        --estimate-sec-per-seed) EST_SEC_PER_SEED="$2"; shift 2 ;;
        --keep)      KEEP=1; shift ;;
        --keep-fitting) KEEP_FITTING=1; shift ;;
        --yes)       ASSUME_YES=1; shift ;;
        -h|--help)   sed -n '2,36p' "$0"; exit 0 ;;
        *) echo "unknown option: $1" >&2; exit 2 ;;
    esac
done

# An explicit empty list is a mistake, not a request for the default: `--seeds ""` used to fall
# through every `${SEEDS:+...}` expansion and run one seed silently, which is the failure this
# flag exists to prevent.
if [ "$SEEDS_GIVEN" = 1 ] && [ -z "$SEEDS" ]; then
    echo "FATAL: --seeds was given an empty value; give a comma-separated list (e.g. 43,44)." >&2
    exit 2
fi

# ---- 5a-reemit. `--fairtest reemit`: ask a KEPT instance to send its captures again (#568) ----
# Not a launch. Nothing is selected, created or leased, so this is delegated before every
# provisioning check and before the commit guard: the code that runs is the box's own checkout,
# not this one. `reemit_captures.sh` owns the refusal (it reads the box's EMIT markers first) and
# the reboot, and it is the only place that needs to know the lifecycle channel.
if [ "$FAIRTEST" = "reemit" ]; then
    if [ -z "$INSTANCE_ARG" ]; then
        echo "FATAL: --fairtest reemit needs --instance ID (the instance the launch kept)." >&2
        exit 2
    fi
    # Frame-owning options describe a launch to fit. `reemit` fits nothing, so they are refused
    # rather than ignored -- the seam this launcher keeps closing (#450).
    if [ -n "$EXPERIMENT$ARMS$DATASET$TRAIN_SIZE$TEST_SIZE$BENCHMARK" ]; then
        echo "FATAL: --fairtest reemit launches nothing; drop --experiment/--arms/--dataset/" >&2
        echo "       --train-size/--test-size/--benchmark. The box's own launch owns the frame." >&2
        exit 2
    fi
    # Provisioning options are meaningless here (no offer is selected, nothing is created). Say so
    # rather than silently dropping them; the tests pass --offer-id through the shared helper.
    [ -n "$OFFER_ID" ] && echo "note: --offer-id is ignored; reemit creates nothing."
    [ "$TRANSPORT" = "ssh" ] && echo "note: --transport is ignored; reemit reads the container log."
    REEMIT_ARGS=(--instance "$INSTANCE_ARG" --yes)
    # Only forward a ceiling the operator chose: the driver sizes its own from the target count,
    # and the launcher's 40-minute default is a launch ceiling, not a transfer one.
    [ "${POLL_MINUTES_GIVEN:-0}" -eq 1 ] && REEMIT_ARGS+=(--poll-minutes "$POLL_MINUTES")
    [ -n "$SEEDS" ] && REEMIT_ARGS+=(--seeds "$SEEDS")
    [ "$KEEP" -eq 1 ] && REEMIT_ARGS+=(--keep)
    [ "$KEEP_FITTING" -eq 1 ] && REEMIT_ARGS+=(--keep-fitting)
    exec bash "$REPO_DIR/scripts/gpu_helpers/reemit_captures.sh" "${REEMIT_ARGS[@]}"
fi

# The benchmark mode owns the frame: it runs ONE fit of a fixed shape, and a dataset, row cap,
# arm list or seed alongside it describes a different measurement. Silently ignoring one is the
# seam failure this launcher keeps closing (#450). Refused before any provider call, so it is free.
if [ -n "$BENCHMARK" ]; then
    case "$BENCHMARK" in
        regressor-fit) ;;
        *) echo "FATAL: unknown --benchmark '$BENCHMARK' (known: regressor-fit)." >&2; exit 2 ;;
    esac
    if [ -n "$EXPERIMENT" ] || [ -n "$ARMS" ] || [ -n "$DATASET" ] || [ -n "$TRAIN_SIZE" ] \
       || [ -n "$TEST_SIZE" ] || [ -n "$SEEDS" ]; then
        echo "FATAL: --benchmark $BENCHMARK owns the frame (one fit: 10,000 rows x 30 epochs)." >&2
        echo "       Drop --experiment/--arms/--dataset/--train-size/--test-size/--seeds;" >&2
        echo "       the probe is one fixed point, not a batch." >&2
        exit 2
    fi
fi

# The fair-test step is its own mode and owns the frame for the same reason.
#   gate    the resolution gate: both Arms, five folds, three seeds, summary only (#555)
#   primary the registered fair test: the same pair run again WITH its captures, one payload
#           block per target, chunked through the log (#564)
if [ -n "$FAIRTEST" ]; then
    case "$FAIRTEST" in
        gate|primary) ;;
        *) echo "FATAL: unknown --fairtest '$FAIRTEST' (known: gate, primary)." >&2; exit 2 ;;
    esac
    if [ -n "$BENCHMARK" ]; then
        echo "FATAL: --fairtest and --benchmark are different modes; set one." >&2; exit 2
    fi
    if [ -n "$EXPERIMENT" ] || [ -n "$ARMS" ] || [ -n "$DATASET" ] || [ -n "$TRAIN_SIZE" ] \
       || [ -n "$TEST_SIZE" ] || [ -n "$SEEDS" ]; then
        echo "FATAL: --fairtest $FAIRTEST owns the frame; drop --experiment/--arms/--dataset/" >&2
        echo "       --train-size/--test-size/--seeds rather than have them ignored." >&2
        exit 2
    fi
    if [ "$FAIRTEST" = "primary" ] && [ "$TRANSPORT" = "ssh" ]; then
        # Not wired rather than broken: the ssh path copies $PULL_SUBDIR into the run tree, and a
        # capture has to land in results/ for the citation check to read it. Say so instead of
        # shipping four captures into a directory nothing checks.
        echo "FATAL: --fairtest primary is wired for the log transport only." >&2
        echo "       Wire the ssh pull to results/ before using it, or drop --transport ssh." >&2
        exit 2
    fi
    # THE FIT COUNT IS THE FRAME (#701). This model used to count `arms x seeds` and call the
    # result a ceiling. The runner fits `folds x seeds x arms`, and each fit is three estimator
    # passes (finetune, validation, final inference). Measured 2026-11-21 on severity_french:
    # 5 folds x 20 seeds x 4 arms = 400 fits took 4 h 26 m on an A100 with 10,000 rows, i.e. about
    # 40 s per fit -- and the old model predicted 2.2 h for it. Folds default to the runner's 5
    # because the bootstrap never passes --folds.
    TARGET_COUNT=4
    if [ -n "${TFM_FAIRTEST_TARGETS:-}" ]; then
        TARGET_COUNT=0
        for _target_name in $TFM_FAIRTEST_TARGETS; do TARGET_COUNT=$(( TARGET_COUNT + 1 )); done
    fi
    ARMS_COUNT=2
    if [ -n "${TFM_FAIRTEST_ARMS:-}" ]; then
        ARMS_COUNT=$(( $(printf '%s' "$TFM_FAIRTEST_ARMS" | tr -cd ',' | wc -c) + 1 ))
    fi
    SEEDS_COUNT=3
    if [ -n "${TFM_FAIRTEST_SEEDS:-}" ]; then
        SEEDS_COUNT=$(( $(printf '%s' "$TFM_FAIRTEST_SEEDS" | tr -cd ',' | wc -c) + 1 ))
    fi
    # The runner's default, and the bootstrap never passes --folds: a knob here would change the
    # estimate and not the run, which is the seam rule this repo keeps closing.
    FOLDS_COUNT=5
    FITS=$(( TARGET_COUNT * ARMS_COUNT * SEEDS_COUNT * FOLDS_COUNT ))
    SEC_PER_FIT="${TFM_SEC_PER_FIT:-45}"
    FIT_MINUTES=$(( (FITS * SEC_PER_FIT + 59) / 60 ))
    # The transfer is paced, not bandwidth-bound, so it is counted in CHUNKS. Measured
    # 2026-11-21: 400 fits produced a 182-chunk capture, i.e. about one chunk per two fits, and
    # one pass took ~2 h at the shipped pacing. Both passes must land before BOOTSTRAP FINISHED.
    EXPECTED_CHUNKS=$(( (FITS + 1) / 2 ))
    TRANSFER_MINUTES="${TFM_TRANSFER_MINUTES:-$(python3 "$REPO_DIR/scripts/gpu_helpers/transfer_minutes.py" \
        --chunks "$EXPECTED_CHUNKS" --pause "${TFM_CHUNK_PAUSE:-20}" \
        --repeat "${TFM_CHUNK_REPEAT:-2}" --passes "${TFM_CHUNK_PASSES:-2}")}"
    REQUIRED_POLL_MINUTES=$(( 15 + FIT_MINUTES + TRANSFER_MINUTES ))
    echo "  frame: $TARGET_COUNT target(s) x $ARMS_COUNT arm(s) x $SEEDS_COUNT seed(s) x $FOLDS_COUNT fold(s) = $FITS fits"
    echo "         ~$FIT_MINUTES min of fits (${SEC_PER_FIT}s each) + ~$TRANSFER_MINUTES min of transfer"
    # A raised row budget multiplies the fit time, so the ceiling scales with it: the measured
    # 10,000-row target takes ~15 min of fits, and cost is close to linear in rows (#572).
    if [ -n "${TFM_TRAIN_ROWS:-}" ] && [ "$TFM_TRAIN_ROWS" -gt 10000 ]; then
        REQUIRED_POLL_MINUTES=$(( REQUIRED_POLL_MINUTES + 20 * TARGET_COUNT * (TFM_TRAIN_ROWS / 10000 - 1) ))
    fi
    if [ "$FAIRTEST" = "primary" ]; then
        echo "         -> ceiling $REQUIRED_POLL_MINUTES min (refused below this)"
    fi
    if [ "$FAIRTEST" = "primary" ] && [ "$POLL_MINUTES" -lt "$REQUIRED_POLL_MINUTES" ]; then
        # The ceiling must cover ~60 min of fits plus ~40 min of paced transfer plus cold start.
        # The gate's own 120 fits took 58.9 min; below this the launch destroys the box mid-emit
        # and pays for compute whose evidence never lands.
        echo "FATAL: --poll-minutes $POLL_MINUTES is below the $REQUIRED_POLL_MINUTES min this" >&2
        echo "       launch needs for $TARGET_COUNT target(s)." >&2
        echo "       A short ceiling pays for the fits and then destroys the evidence." >&2
        exit 2
    fi
fi

# DO NOT export VAST_API_KEY -- it silently breaks authentication.
# Measured: supplying the key explicitly (env var or --api-key) yields
#   401 "requires you to have logged in using Two Factor Authentication"
# even when the value is byte-identical to the CLI's config file (sha256-verified),
# while letting the CLI read that file succeeds. The 2FA session is bound to the key
# loaded from the config file. So `~/.config/vastai/vast_api_key` (mode 600) is the
# CLI's store and must stay -- the keychain is used for the TabPFN token only.
#
# Secrets now follow ONE RULE: each is a mode-600 file under ~/.config (FileVault is
# on, so that is encrypted at rest). keys.sh owns reading them.

# TabPFN token: the FILE is authoritative. An environment variable that DIFFERS is
# treated as a bug signal, not as an override.
#
# This used to be "env wins if set", which is dangerous in a specific, silent way: a
# stale TABPFN_TOKEN left exported in an interactive shell would be embedded into the
# onstart script and rejected by the API on the box (401), while every local check
# looked healthy -- the stale value still has the same length and prefix, so nothing
# about it looks wrong. The runner now reads the file, and when the environment
# supplies a different value it says so with short hashes instead of quietly picking
# one. The sha is printed on every run so the value that reached the box can be
# compared against the local one.
sha12() { printf '%s' "$1" | { shasum -a 256 2>/dev/null || sha256sum 2>/dev/null; } | cut -c1-12; }

FILE_TOK=""
if [ -f "$REPO_DIR/scripts/gpu_helpers/keys.sh" ]; then
    FILE_TOK="$(bash "$REPO_DIR/scripts/gpu_helpers/keys.sh" get tabpfn 2>/dev/null || true)"
fi
ENV_TOK="${TABPFN_TOKEN:-}"

if [ -n "$FILE_TOK" ] && [ -n "$ENV_TOK" ] && [ "$FILE_TOK" != "$ENV_TOK" ]; then
    echo "WARNING: TABPFN_TOKEN is exported AND differs from ~/.config/tfm/keys.env" >&2
    echo "         env  sha=$(sha12 "$ENV_TOK")" >&2
    echo "         file sha=$(sha12 "$FILE_TOK")" >&2
    echo "         Using the FILE. Clear the stale variable so this cannot recur:" >&2
    echo "           unset TABPFN_TOKEN" >&2
fi

if [ -n "$FILE_TOK" ]; then
    TABPFN_TOKEN="$FILE_TOK"
    echo "[auth] TABPFN_TOKEN <- ~/.config/tfm/keys.env (sha $(sha12 "$TABPFN_TOKEN"))"
elif [ -n "$ENV_TOK" ]; then
    TABPFN_TOKEN="$ENV_TOK"
    echo "[auth] TABPFN_TOKEN <- environment (sha $(sha12 "$TABPFN_TOKEN"))"
fi

: "${TABPFN_TOKEN:?No TABPFN_TOKEN. Store it with:
    bash scripts/gpu_helpers/keys.sh add tabpfn   (copy the key first)}"

# ---- TabPFN licence preflight (FREE -- runs before any GPU is provisioned) ----
# A token that AUTHENTICATES is not a token whose LICENCE is ACCEPTED. The API
# answers those separately (/protected vs /account/license), and renting a GPU to
# discover the difference costs a whole run.
#
# keys.sh owns this check because the endpoint's `version` parameter is a LICENCE
# NAME taken from the HuggingFace model card ("tabpfn-3-license-v1.0"), NOT a
# package version. Querying it with "8.5.0" returns {"accepted":false} for every
# value -- including ones that do not exist -- which reads exactly like an
# unaccepted licence. That false alarm already sent us chasing a licence that was
# accepted all along. One owner per fact: do not re-implement this here.
#
# Exit codes: 0 accepted, 1 not accepted, 2 could not tell.
if [ "${SKIP_LICENSE_CHECK:-0}" != "1" ]; then
    LIC_OUT="$(bash "$REPO_DIR/scripts/gpu_helpers/keys.sh" licence 2>&1)"; LIC_RC=$?
    if [ "$LIC_RC" -eq 0 ]; then
        echo "[auth] $LIC_OUT"
    else
        printf '%s\n' "$LIC_OUT" | sed 's/^/  /' >&2
        if [ "$LIC_RC" -eq 1 ]; then
            echo "FATAL: the licence is not accepted, so every arm would fail." >&2
            echo "       No GPU was provisioned, so this cost nothing." >&2
        else
            echo "FATAL: could not verify the licence -- refusing to rent a GPU blind." >&2
            echo "       Re-run, or set SKIP_LICENSE_CHECK=1 to bypass." >&2
        fi
        exit 4
    fi
fi

INSTANCE_ID=""
T_CREATE=""; T_RUNNING=""; T_END=""
# CUDA is RESOLVED, not initialised: an exported CUDA=<host cuda> is the operator's answer for a
# pinned offer whose entry has gone from the live list (#528). Blanking it here made every
# `CUDA=` override silently a default.
GPU_NAME=""; DPH=""; GPU_RAM=""; CPU_RAM="${CPU_RAM:-}"; REL=""; CUDA="${CUDA:-}"
BOOTSTRAP_RC=""
# The bootstrap's terminal result (#425): ran / refused / failed and its single-line reason.
# Carried into the run record (and so the ledger), not only the log.
RUN_OUTCOME=""
RUN_OUTCOME_REASON=""
# Record a launcher-side failure without clobbering a bootstrap/abort reason already set.
fail_outcome() {
    if [ -z "$RUN_OUTCOME" ] || [ "$RUN_OUTCOME" = "ran" ]; then
        RUN_OUTCOME="failed"
        RUN_OUTCOME_REASON="$1"
    fi
}
# Recorded so a host that successfully pulls this image can be reused: a warm
# image cache is what separates the pulls that completed from the ones that stalled.
MACHINE_ID=""; HOST_ID=""
# record_run is called from the EXIT trap AND from the retry path, and a re-exec
# would otherwise append a duplicate ledger row for the same instance.
RECORDED=0
# A mocked `vastai` (scripts/gpu_helpers/mock_vastai.sh) cannot spend money, so a run
# driven by it must never be mistakable for a real one -- at the record level, not only
# in whoever's memory. Detected here, passed to the box, recorded in both records.
VASTAI_BIN="$(command -v vastai 2>/dev/null || true)"
case "$VASTAI_BIN" in
    *mock*) DRY_RUN=1 ;;
    # The path test alone misses a mock copied to a neutral name, which is how the tests
    # install it -- and a mock left undetected records `dry_run: false`, making a zero-cost
    # run indistinguishable from a paid one. Ask the file what it is.
    *) if [ -n "$VASTAI_BIN" ] && head -3 "$VASTAI_BIN" 2>/dev/null | grep -q "Test double for the vastai CLI"
       then DRY_RUN=1
       else DRY_RUN=0
       fi ;;
esac
export TFM_DRY_RUN="$DRY_RUN"
# One id for the whole run: it is interpolated into the onstart environment so the
# box-written manifest and this runner's cost record share a join key.
# A mocked run may state the commit the box could check out (#256), because the test
# checkout is neither HEAD-on-remote nor a PR merge ref. It is honoured ONLY when the
# provider is the mock: on a real run an ambient export would silently pin the box to an
# older commit while the local tree is something else, which is the class of mistake the
# guard exists to refuse.
HEAD_SHA="$(git -C "$REPO_DIR" rev-parse HEAD 2>/dev/null || echo unknown)"
if [ "$DRY_RUN" = 1 ] && [ -n "${TFM_COMMIT_SHA:-}" ]; then
    TFM_COMMIT_SHA_IS_FROM_ENV=1
else
    TFM_COMMIT_SHA="$HEAD_SHA"
    TFM_COMMIT_SHA_IS_FROM_ENV=0
fi
# The box clones THIS branch; the launcher states it rather than leaving the bootstrap to
# its own default, so both ends agree on which branch is being run.
BRANCH="${BRANCH:-main}"
RUN_STAMP="$(date -u +%Y%m%dT%H%M%SZ)"

# Every temporary file this launch writes lives under ONE directory named for the launch.
# The container log IS the artifact transfer channel in `--transport onstart`, so two launches
# sharing $RUN_OUT pull each other's payloads: measured 2026-11-05, two of three
# concurrent batches wrote another batch's seeds and reported `verified=24` while doing it (#426).
LAUNCH_TMP="$(mktemp -d "${TMPDIR:-/tmp}/tfm-launch.XXXXXX")"
RUN_OUT="$LAUNCH_TMP/run_out.txt"
LOG_NEXT="$LAUNCH_TMP/log_next.txt"
# Two names, deliberately: the merged chunks and a single log window must not share a file, or
# the one that arrives last silently becomes the payload (the first cut of #564 did exactly that).
ARTIFACTS_RAW="$LAUNCH_TMP/artifacts.raw"
LOG_WINDOW_RAW="$LAUNCH_TMP/log_window.raw"
# The registered fair test ships a capture per target, far larger than one poll of the log can
# read, so it arrives as sequence-numbered chunks merged across polls (#564).
CHUNKS_DIR="$LAUNCH_TMP/chunks"
PRIMARY_MODE=0
[ "${FAIRTEST:-}" = "primary" ] && PRIMARY_MODE=1
CAPTURE_DEST="$REPO_DIR/results"
# Primary-mode defaults, measured 2026-11-12 (#566): a 20,000-line window holds ten 2,000-line
# chunks, 20 s of pause keeps one visible for ~3 minutes, and each chunk is emitted twice because
# a `vastai logs` poll can stall for 13 minutes -- the first live run sealed 2 chunks of 9.
if [ "$PRIMARY_MODE" = 1 ]; then
    # A suspended laptop is indistinguishable from a stalled poll, and it is the failure that
    # actually lost a run on 2026-11-12: the machine slept 13:10:51-13:22:41 and the payload
    # scrolled out of the window while the poller was not running. No timeout can help -- the
    # process is not running to enforce one -- so say it before the money starts.
    if command -v pmset >/dev/null 2>&1 && ! pgrep -x caffeinate >/dev/null 2>&1; then
        echo "WARNING: no caffeinate assertion found. If this machine sleeps mid-run, the poller" >&2
        echo "         stops while the box keeps emitting, and the chunks emitted meanwhile are" >&2
        echo "         unrecoverable. Launch under: caffeinate -dimsu bash scripts/gpu_helpers/vast_run.sh ..." >&2
    fi
    # Which targets this launch runs. The registered matrix is all four; a narrower list is how a
    # transport canary costs one target instead of four, and how a single lost target is re-run
    # without re-running the rest (#566).
    TFM_FAIRTEST_TARGETS="${TFM_FAIRTEST_TARGETS:-frequency_french frequency_spanish severity_french severity_spanish}"
    export TFM_FAIRTEST_TARGETS
    EXPECT_CAPTURES=0
    for _target in $TFM_FAIRTEST_TARGETS; do EXPECT_CAPTURES=$(( EXPECT_CAPTURES + 1 )); done
    : "${POLL_TAIL:=8000}"
    : "${TFM_CHUNK_LINES:=1500}"
    : "${TFM_CHUNK_PAUSE:=20}"
    : "${TFM_CHUNK_REPEAT:=2}"
    : "${TFM_CHUNK_PASSES:=2}"
    # A chunk is visible for about pause x repeat seconds, and the launcher polls every ~10-15 s.
    # Measured 2026-11-21: pause 5 / repeat 2 / passes 1 lost 5 of 48 chunks and needed an 8-minute
    # recovery. The relation is deterministic, so refuse the combination rather than rediscover it
    # on a rented box. TFM_TRANSPORT_OVERRIDE=1 accepts it deliberately.
    # A mocked transport has no reader to outrun, so the guard does not apply to it; every real
    # fair-test launch does have one.
    if [ -z "${MOCK_OUTPUT_TREE:-}" ] && { [ $(( TFM_CHUNK_PAUSE * TFM_CHUNK_REPEAT )) -lt 20 ] || [ "$TFM_CHUNK_PASSES" -lt 2 ]; }; then
        if [ "${TFM_TRANSPORT_OVERRIDE:-0}" != "1" ]; then
            echo "FATAL: chunk pacing too tight — pause ${TFM_CHUNK_PAUSE}s x repeat ${TFM_CHUNK_REPEAT}" >&2
            echo "       = $(( TFM_CHUNK_PAUSE * TFM_CHUNK_REPEAT ))s visible per chunk (need >= 20s), passes ${TFM_CHUNK_PASSES} (need >= 2)." >&2
            echo "       measured 2026-11-21: pause 5 / repeat 2 / passes 1 lost 5 of 48 chunks." >&2
            echo "       set TFM_TRANSPORT_OVERRIDE=1 to launch anyway, deliberately." >&2
            exit 2
        fi
        echo "WARNING: TFM_TRANSPORT_OVERRIDE=1 — launching with tight chunk pacing." >&2
    fi
    export TFM_CHUNK_LINES TFM_CHUNK_PAUSE TFM_CHUNK_REPEAT TFM_CHUNK_PASSES
fi
cleanup_launch_tmp() { [ -n "${LAUNCH_TMP:-}" ] && rm -rf "$LAUNCH_TMP"; }

# Record what a run actually cost, so the cost model in the runbook can be
# replaced with measurements instead of assumptions. Writes one JSON per run
# plus an appended CSV ledger we can aggregate across runs.
record_run() {
    [ -z "$INSTANCE_ID" ] && return 0
    [ -z "$T_CREATE" ] && return 0
    # Idempotent: the EXIT trap and the retry path can both reach here, and a
    # re-exec must not append a second ledger row for the same instance.
    [ "$RECORDED" -eq 1 ] && return 0
    RECORDED=1

    local end="${T_END:-$(date -u +%s)}"
    local wall_s=$(( end - T_CREATE ))
    [ "$wall_s" -lt 0 ] && wall_s=0
    if [ -z "$RUN_OUTCOME" ]; then
        RUN_OUTCOME="failed"
        RUN_OUTCOME_REASON="${ABORT_REASON:-launch ended before the bootstrap ran}"
    fi

    mkdir -p "$OUTDIR"

    python3 - "$REPO_DIR" "$RUN_STAMP" "$wall_s" "$OUTDIR" "$RUN_OUTCOME" "$RUN_OUTCOME_REASON" <<PY
import csv, json, os, sys
repo, stamp, wall_s, outdir = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
outcome, outcome_reason = sys.argv[5], sys.argv[6]
os.makedirs(outdir, exist_ok=True)

rec = {
    "run_id": stamp,
    "instance_id": "$INSTANCE_ID",
    "gpu_name": "$GPU_NAME",
    "dph_total": float("$DPH" or 0),
    "gpu_ram_gb": float("$GPU_RAM" or 0),
    "cpu_ram_gb": float("$CPU_RAM" or 0),
    "reliability": "$REL",
    "cuda_max_good": "$CUDA",
    "image": "$IMAGE",
    "transport": "$TRANSPORT",
    "arms": "$ARMS",
    "machine_id": "$MACHINE_ID",
    "host_id": "$HOST_ID",
    "attempt": "$ATTEMPT",
    "credit_before_usd": "$CREDIT_USD" or None,
    "disk_requested_gb": "$DISK",
    "t_create": "$T_CREATE",
    "t_running": "$T_RUNNING",
    "t_end": "$end",
    "wall_seconds": wall_s,
    "wall_minutes": round(wall_s / 60.0, 2),
    "est_cost_usd": round(wall_s / 3600.0 * float("$DPH" or 0), 4),
    "bootstrap_rc": "$BOOTSTRAP_RC",
    "outcome": outcome,
    "outcome_reason": outcome_reason,
    "abort_reason": "$ABORT_REASON",
}

with open(os.path.join(outdir, f"run_{stamp}.json"), "w") as f:
    json.dump(rec, f, indent=2)

ledger_path = os.path.join(outdir, "run_ledger.csv")
# The ledger is derived from the record, so a record that gains a field must migrate the file
# rather than append a wider row to a narrower header. That logic lives in ledger.py because a
# test cannot reach code inside this heredoc, and because this heredoc is UNQUOTED: a literal
# dollar sign here would be expanded by the shell. See #416.
sys.path.insert(0, os.path.join(repo, "scripts", "gpu_helpers"))
import ledger as ledger_mod

status = ledger_mod.append(ledger_path, rec, stamp)
if status == ledger_mod.MIGRATED:
    print("[cost] ledger header changed -> every existing row migrated to the new field set")
elif status == ledger_mod.QUARANTINED:
    print("[cost] ledger was unreadable -> moved aside and started fresh")

print("[cost] wall %s min x $%s/hr = $%s"
      % (rec['wall_minutes'], rec['dph_total'], rec['est_cost_usd']))
print("[cost] recorded -> %s + %s" % (os.path.join(outdir, "run_%s.json" % stamp), os.path.join(outdir, "run_ledger.csv")))
PY
}

cleanup() {
    local status=$?
    # Remove the generated onstart script, which holds the token. This runs on EVERY
    # exit path including failures and signals -- the leak happened because the only
    # cleanup was an inline `rm` on the success path, which an abort never reached.
    [ -n "${ONSTART_DIR:-}" ] && rm -rf "$ONSTART_DIR" 2>/dev/null
    # SAVE THE LOG BEFORE DESTROYING. A destroyed instance's log is gone for good: `vastai logs`
    # then answers "No such container", so a failed run becomes undiagnosable after the fact -- and
    # two real failures were lost exactly that way. The log is the box's only narrative: what the
    # bootstrap did, which arms ran, and how each of them failed. It is written beside the run's
    # other records, before the record itself, so the record can read it.
    if [ -n "$INSTANCE_ID" ]; then
        # Under $OUTDIR, like every other record of the launch. That is what VAST_OUTDIR
        # exists for (#280): a mock or dry launch must not dress up as a paid one by leaving
        # a log in the directory the runbook treats as the box's narrative. A real launch's
        # default still resolves to outputs/gpu-pilot/logs.
        LOG_DIR="$OUTDIR/logs"
        LOG_FILE="$LOG_DIR/${RUN_STAMP:-run}.log"
        mkdir -p "$LOG_DIR" 2>/dev/null
        if vastai logs "$INSTANCE_ID" > "$LOG_FILE" 2>&1; then
            echo "[log] saved $(wc -l < "$LOG_FILE" | tr -d ' ') lines -> $LOG_FILE"
        else
            echo "[log] could NOT fetch the container log (the instance may already be gone)"
        fi
    fi

    # Record BEFORE releasing: the record must survive a failed release.
    record_run
    if [ -n "$LEASE_FILE" ]; then
        if [ "$KEEP" -eq 1 ] && [ -n "$INSTANCE_ID" ]; then
            echo; echo "--- --keep: NOT destroying $INSTANCE_ID ---"
            lease_keep
            echo "    destroy manually:  vastai destroy instance $INSTANCE_ID -y"
            echo "    (the instance is BILLING until you do)"
        else
            echo
            if ! lease_release "exit"; then
                status=1
            fi
        fi
    fi
    # The launch's temp directory dies with it. Nothing outside it is shared with another launch.
    cleanup_launch_tmp
    exit "$status"
}
trap cleanup EXIT

# Provisioning failed in a way that will not fix itself: destroy the instance so it
# stops accruing storage, record the cost, and -- if attempts remain -- re-exec the
# whole run with this host excluded so the retry lands somewhere new.
#
# Re-exec rather than an in-process loop: the provisioning path is long and mostly
# inline, and a fresh process guarantees no stale state (INSTANCE_ID, T_CREATE, the
# captured image) leaks into the next attempt. exec skips the EXIT trap, so the
# destroy and record above must be complete first -- hence their idempotence guards.
retry_or_die() {
    echo "$*" >&2
    record_run
    if [ "$KEEP" -eq 1 ]; then
        echo "FATAL: --keep is set, so this run cannot retry without leaving an instance." >&2
        exit 2
    fi
    # A retry is legal only after a confirmed release. On failure, keep the instance id:
    # the EXIT trap will try once more, and the operator gets the one-line destroy command.
    if ! lease_release "retry"; then
        echo "FATAL: release failed; refusing to retry while an instance may be billing." >&2
        exit 2
    fi
    INSTANCE_ID=""      # confirmed gone; the trap must not try again
    if [ "$ATTEMPT" -lt "$MAX_ATTEMPTS" ] && [ -n "$MACHINE_ID" ]; then
        echo "--- attempt $ATTEMPT/$MAX_ATTEMPTS failed on machine $MACHINE_ID; retrying ---" >&2
        export ATTEMPT=$(( ATTEMPT + 1 ))
        export LEASE_ATTEMPT=$(( ${LEASE_ATTEMPT:-1} + 1 ))
        export LEASE_LAUNCH_ID
        export EXCLUDE_MACHINES="$EXCLUDE_MACHINES $MACHINE_ID"
        exec bash "$SELF" "${ORIG_ARGS[@]}"
    fi
    echo "FATAL: provisioning failed after $ATTEMPT attempt(s); not retrying." >&2
    exit 2
}

# ---- 1. Auth ----
echo "=== 1/7 auth ==="
if ! vastai show user >/dev/null 2>&1; then
    echo "no 2FA session; launching vast_login.sh"
    bash "$REPO_DIR/scripts/gpu_helpers/vast_login.sh" || exit 2
fi
echo "session OK"

# ---- 1b. Credit ----
# The price ceiling bounds the RATE; nothing bounded the BALANCE. A run could start with
# nothing left and fail after paying for provisioning, or spend past a threshold nobody set.
# Two numbers, both overridable: refuse below MIN_CREDIT_USD, warn below WARN_CREDIT_USD.
# An unreadable balance warns and continues -- a provider schema change must not stop a run
# whose cost is already controlled by the ceiling -- but it is recorded, not assumed.
MIN_CREDIT_USD="${MIN_CREDIT_USD:-1.00}"
WARN_CREDIT_USD="${WARN_CREDIT_USD:-2.00}"
CREDIT_USD="$(vastai show user --raw 2>/dev/null | python3 -c "
import json, sys
try:
    d = json.load(sys.stdin)
    value = d.get(\"credit\")
    print(f\"{float(value):.4f}\" if value is not None else \"\")
except Exception:
    print(\"\")
" 2>/dev/null || true)"
if [ -z "$CREDIT_USD" ]; then
    echo "WARNING: could not read the account credit; continuing under the price ceiling only." >&2
else
    echo "credit: \$$CREDIT_USD"
    if python3 -c "import sys; sys.exit(0 if float('$CREDIT_USD') < float('$MIN_CREDIT_USD') else 1)"; then
        echo "FATAL: \$$CREDIT_USD credit is below the \$$MIN_CREDIT_USD floor." >&2
        echo "       top up, or lower MIN_CREDIT_USD deliberately." >&2
        exit 2
    fi
    if python3 -c "import sys; sys.exit(0 if float('$CREDIT_USD') < float('$WARN_CREDIT_USD') else 1)"; then
        echo "WARNING: \$$CREDIT_USD credit is below the \$$WARN_CREDIT_USD warning threshold." >&2
    fi
    # The floor bounds the balance; nothing compared it to what this launch could SPEND. Measured
    # 2026-11-22: a gate printed a 582-minute ceiling against $3.70 of credit and started anyway.
    # Warn with both numbers, so the mismatch is visible before provisioning rather than after.
    PROJECTED_USD="$(awk -v m="$POLL_MINUTES" -v r="$MAX_DPH" 'BEGIN { printf "%.2f", m / 60 * r }')"
    if awk -v c="$CREDIT_USD" -v p="$PROJECTED_USD" 'BEGIN { exit !(p > c) }'; then
        echo "WARNING: this launch cannot be afforded if it runs to its ceiling." >&2
        echo "         ceiling \$$PROJECTED_USD ($POLL_MINUTES min x \$$MAX_DPH/hr) vs balance \$$CREDIT_USD." >&2
        echo "         shorten --poll-minutes, lower --max-dph, or top up." >&2
    else
        echo "projection: \$$PROJECTED_USD ceiling vs \$$CREDIT_USD balance — affordable"
    fi
fi

# Preflight: surface any instance left over from a previous run. A leaked
# instance bills continuously, so it is worth one extra API call to catch here.
LEAKS="$(vastai show instances --raw 2>/dev/null | python3 -c "
import json, sys
try:
    d = json.load(sys.stdin)
except Exception:
    raise SystemExit
insts = d if isinstance(d, list) else d.get('instances', [])
for i in insts:
    label = i.get('label') or ''
    if label == 'tabpfn-pilot' or label.startswith('tabpfn-pilot-'):
        print('  id=%s status=%s gpu=%s dph=%s' % (i.get('id'), i.get('actual_status'),
                                                  i.get('gpu_name'), i.get('dph_total')))
" 2>/dev/null)"
if [ -n "$LEAKS" ]; then
    echo "WARNING: 'tabpfn-pilot' instances already exist and are BILLING:" >&2
    echo "$LEAKS" >&2
    echo "         destroy with:  vastai destroy instance <id> -y" >&2
    # A concurrent launch is the documented case (#423): its siblings carry the same label, and
    # refusing here made parallel batches impossible without piping 'y' into a prompt whose job is
    # to catch money leaking. --yes already means "do not ask", so it answers this one too.
    if [ "$ASSUME_YES" -eq 1 ]; then
        echo "         --yes: continuing (a concurrent launch is expected to see its siblings)." >&2
    else
        printf 'Continue anyway? [y/N] '
        read -r _leak_reply
        case "$_leak_reply" in [yY]*) ;; *) echo "aborted"; exit 2 ;; esac
    fi
fi

# ---- 2. Select an offer (restricted to usable architectures) ----
# ---- 1b. Does this batch fit in the poll window? ----
# Checked BEFORE an offer is picked, so a refusal costs nothing. The failure it prevents is
# not "the run is late" -- it is "the run is discarded": past the poll, the launcher exits
# non-zero, the trap destroys the instance, and the payload never ships.
if [ -n "$SEEDS" ]; then
    SEED_COUNT="$(printf '%s' "$SEEDS" | awk -F, '{print NF}')"
elif [ -n "$EXPERIMENT" ]; then
    # Omitting --seeds against a declared experiment runs its whole declared range (#450), so
    # count the declaration, not one seed (#826). A refusal here still costs nothing.
    SEED_COUNT="$(python3 "$REPO_DIR/scripts/gpu_helpers/declared_seeds.py" "$EXPERIMENT")" || {
        echo "FATAL: cannot resolve the seed count of declared experiment '$EXPERIMENT'." >&2
        exit 2
    }
else
    SEED_COUNT=1
fi
# An estimate of 0 makes every batch fit and disables the guard while looking applied.
case "$EST_SEC_PER_SEED" in
    ''|*[!0-9]*|0)
        echo "FATAL: --estimate-sec-per-seed must be a positive integer of seconds." >&2
        echo "  0 disables the poll guard silently; measure the per-seed time instead." >&2
        exit 2 ;;
esac
# The sum and the refusal live in fit_guard.sh, which batch_run.sh sources too: a harness
# that sized a batch differently from this guard would reintroduce #414 at the batch level.
if ! batch_fits "$SEED_COUNT" "$EST_SEC_PER_SEED" "$BOOT_EST_SECONDS" "$POLL_MINUTES"; then
    batch_refuse "$SEED_COUNT" "$EST_SEC_PER_SEED" "$BOOT_EST_SECONDS" "$POLL_MINUTES"
    exit 2
fi

echo "=== 2/7 selecting offer (pick=$PICK ceiling=\$$MAX_DPH/hr min-vram=${MIN_VRAM}GB) ==="

if [ -z "$OFFER_ID" ]; then
    vastai search offers "$QUERY" -o dph --raw 2>/dev/null > "$LAUNCH_TMP/candidates.json"
    # The 6th argument is the machine_id skip-list. On a retry that is the host
    # that just failed; without it the (stable) ranking re-picks it and we pay to
    # rediscover the same bad pull.
    SELECTOR_OUT="$(python3 "$REPO_DIR/scripts/gpu_helpers/select_offer.py" \
        "$PICK" "$MAX_DPH" "$GPU_ALLOW" "$MIN_VRAM" $LAUNCH_TMP/candidates.json \
        "$(printf '%s' "$EXCLUDE_MACHINES" | tr ' ' ',')")"
    read -r OFFER_ID GPU_NAME DPH CUDA DLPERF CPU_RAM GPU_RAM DISK_SP REL <<< "$SELECTOR_OUT"
    if [ -z "$OFFER_ID" ]; then
        echo "FATAL: no usable offer within \$$MAX_DPH/hr. Widen with --max-dph / --gpu-allow." >&2
        exit 2
    fi
    echo "selected: id=$OFFER_ID gpu=$GPU_NAME \$$DPH/hr dlperf=$DLPERF cuda<=$CUDA ram=${CPU_RAM}GB vram=${GPU_RAM}GB disk=${DISK_SP}GB rel=$REL"
else
    echo "using caller-supplied offer id $OFFER_ID"
    # THE IMAGE IS CHOSEN BEFORE CREATE, so a pinned offer must still supply the host's CUDA
    # ceiling. This used to hardcode 12.4, which silently selected a torch build with no kernels
    # for the card: measured 2026-11-11, a Blackwell RTX PRO 4000 (sm_120) on a cu124 image
    # reached the first epoch and died with "no kernel image is available" (#528, $0.0226).
    # Ask the live offer list rather than guess; CUDA=<host cuda> overrides.
    if [ -z "${CUDA:-}" ]; then
        CUDA="$(vastai search offers "$QUERY" -o dph --raw 2>/dev/null | python3 -c '
import json, sys
want = sys.argv[1]
try:
    rows = json.load(sys.stdin)
except Exception:
    raise SystemExit
for row in rows if isinstance(rows, list) else []:
    if str(row.get("id")) == want and row.get("cuda_max_good"):
        print(row["cuda_max_good"])
        break
' "$OFFER_ID" 2>/dev/null || true)"
    fi
    if [ -z "${CUDA:-}" ]; then
        echo "FATAL: --offer-id $OFFER_ID is not in the current offer list, so its CUDA ceiling" >&2
        echo "       cannot be read. Set CUDA=<host cuda> (e.g. CUDA=13.0), or drop --offer-id" >&2
        echo "       so the selector reads it from the offer it picks." >&2
        exit 2
    fi
    echo "host cuda<=$CUDA (from the offer)"
fi

# ---- 3. Image matched to host CUDA ----
if [ -z "$IMAGE" ]; then
    # Image selection logic and the tag matrix live in pick_image.py -- see that
    # file for the two constraints (CUDA <= host ceiling, torch >= 2.5).
    IMAGE="$(python3 "$REPO_DIR/scripts/gpu_helpers/pick_image.py" "${CUDA:-12.4}")"
fi
echo "=== 3/7 image: $IMAGE (host cuda<=${CUDA:-?}) ==="

# ---- 4. SSH key (only needed for the ssh transport) ----
if [ "$TRANSPORT" = "ssh" ]; then
    echo "=== 4/7 ssh key (required for --transport ssh) ==="
    SSH_KEY_OUT="$(vastai create ssh-key "$(cat "$HOME/.ssh/id_ed25519.pub" 2>/dev/null || echo '')" 2>&1)"
    if printf '%s' "$SSH_KEY_OUT" | grep -q "Failed with error"; then
        echo "FATAL: could not register an ssh key --" >&2
        printf '%s' "$SSH_KEY_OUT" | grep -o 'Failed with error.*' | head -1 >&2
        echo "       'Team SSH keys are not supported' means the API key is team-scoped." >&2
        echo "       Switch with 'vastai set api-key <PERSONAL_KEY>' or drop --transport ssh." >&2
        exit 2
    fi
    echo "ssh key registered"
else
    echo "=== 4/7 ssh key: SKIPPED (api-only transport; no key needed) ==="
fi

# ---- 5. Create ----
echo "=== 5/7 creating instance (disk=${DISK}GB arms=$ARMS transport=$TRANSPORT) ==="
if [ "$ASSUME_YES" -eq 0 ]; then
    printf 'Proceed? [y/N] '
    read -r REPLY
    case "$REPLY" in [yY]*) ;; *) echo "aborted"; exit 0 ;; esac
fi

# ---- 5b. Build the onstart script ----
# THE TRANSPORT: `vastai execute` is NOT a shell -- it runs only ls/rm/du, so
# shipping a script through it fails with 400 "Invalid command given". A
# team-context account also cannot register an SSH key (show ssh-keys -> []).
# That leaves --onstart, which runs at container boot. --onstart takes a FILENAME
# (unlike --onstart-cmd, which is one argument capped around 4048 chars), so
# length is not a concern.
# The onstart script carries the license token verbatim. It is generated OUTSIDE the
# repository on purpose: it previously lived at $REPO_DIR/scripts/gpu_helpers/.onstart.$$.sh,
# and although the run deletes it (below), an aborted run skips that -- four such files
# were left in the working tree and swept into a commit by a directory-wide `git add`,
# putting a live token into the shared remote's history. A /tmp path cannot be committed
# by accident. ONSTART_DIR is removed by the EXIT trap.
# ---- Fail locally, for free, if the box could not run this commit ----
# The box clones $BRANCH and then checks out the commit resolved here. If that commit is not on
# the remote branch, the box can only refuse -- after an instance has been created and billed.
# That happened once: $0.0039 and a minute to learn a local fact. The box keeps its own check,
# which is authoritative because it verifies the actual tree; this is the fast-fail in front of it.
git -C "$REPO_DIR" fetch -q origin "$BRANCH" 2>/dev/null || true
if ! git -C "$REPO_DIR" merge-base --is-ancestor "$TFM_COMMIT_SHA" "origin/$BRANCH" 2>/dev/null; then
    echo "REFUSING: this checkout is at $TFM_COMMIT_SHA, which is not on origin/$BRANCH." >&2
    # Say so when the sha did not come from the checkout, or the first line is a lie.
    [ "$TFM_COMMIT_SHA_IS_FROM_ENV" = 1 ] && \
        echo "  (that commit was supplied by TFM_COMMIT_SHA; this checkout is at $HEAD_SHA)" >&2
    echo "The box clones $BRANCH, so it could not run this commit -- refusing before provisioning." >&2
    exit 2
fi
echo "commit $TFM_COMMIT_SHA is on origin/$BRANCH -- the box can run it"

ONSTART_DIR="$(mktemp -d "${TMPDIR:-/tmp}/tfm-onstart.XXXXXX")"
ONSTART_FILE="$ONSTART_DIR/onstart.sh"
# The inlined bootstrap ships COMPRESSED. The CLI sends this file's CONTENTS through the API's
# `onstart` field -- the server calls it `args` -- and that field is capped at 16384 bytes. The
# bootstrap alone is ~16.3 KB, so pasting it verbatim made the create call fail with
#   400/3471: len(args) > 16384
# The comment that used to live here asserted "length is not a concern" because --onstart takes
# a FILENAME rather than one argument. That belief was never tested; the first real run disproved
# it. gzip+base64 takes ~16.3 KB to ~9 KB, which fits with room to spare.
# The experiment owns the dataset, sizes and seed. A launcher that also set them would be
# two sources of truth, which is the class of failure #238 exists to remove.
if [ -n "$EXPERIMENT" ] && { [ -n "$DATASET" ] || [ -n "$TRAIN_SIZE" ] || [ -n "$TEST_SIZE" ]; }; then
    echo "--experiment $EXPERIMENT owns the dataset and row sizes; drop --dataset/--train-size/--test-size" >&2
    exit 2
fi

BOOTSTRAP_B64="$(gzip -9c "$REPO_DIR/scripts/gpu_helpers/bootstrap_pilot.sh" | base64 | tr -d '\n')"

{
    echo '#!/bin/bash'
    echo "# generated by vast_run.sh; contains a secret, never commit or keep"
    printf 'export TABPFN_TOKEN=%q\n' "$TABPFN_TOKEN"
    [ -n "$EXPERIMENT" ] && printf 'export EXPERIMENT=%q\n' "$EXPERIMENT"
    printf 'export ARMS=%q\n' "$ARMS"
    [ -n "$DATASET" ] && printf 'export DATASET=%q\n' "$DATASET"
    [ -n "$TRAIN_SIZE" ] && printf 'export TRAIN_SIZE=%q\n' "$TRAIN_SIZE"
    [ -n "$TEST_SIZE" ] && printf 'export TEST_SIZE=%q\n' "$TEST_SIZE"
    [ -n "$SEEDS" ] && printf 'export SEEDS=%q\n' "$SEEDS"
    # The benchmark mode travels as its own export: the box branches on it before the arm
    # loop, so an empty value must not be exported (the box's default is "run arms").
    [ -n "$BENCHMARK" ] && printf 'export BENCHMARK=%q\n' "$BENCHMARK"
    [ -n "$FAIRTEST" ] && printf 'export FAIRTEST=%q\n' "$FAIRTEST"
    # Identity for the audit record. The container image is chosen at RUN TIME from the
    # host's CUDA capability, so it is a moving part -- a re-run has to be able to say
    # which image produced the numbers, and the box has no way to know it otherwise.
    # RUN_STAMP is the join key between the box-written manifest and the runner's cost
    # record. MACHINE_ID/HOST_ID may still be empty here (they are parsed from the
    # create response, after this file is built); empty values are recorded as null.
    printf 'export TFM_DRY_RUN=%q\n' "$DRY_RUN"
    printf 'export TFM_RUN_STAMP=%q\n' "$RUN_STAMP"
    printf 'export TFM_COMMIT_SHA=%q\n' "$TFM_COMMIT_SHA"
    printf 'export BRANCH=%q\n' "$BRANCH"
    printf 'export TFM_IMAGE_REF=%q\n' "$IMAGE"
    printf 'export TFM_MACHINE_ID=%q\n' "${MACHINE_ID:-}"
    printf 'export TFM_HOST_ID=%q\n' "${HOST_ID:-}"
    # ---- operator-set pass-throughs ---------------------------------------------
    # Every variable the box READS and the operator may set is forwarded here. A name missing
    # from this list is not an error the box can see: bootstrap substitutes its own default, so
    # a pin the operator believes they set becomes the default, silently. That is the class this
    # block exists to close (#450): `--seeds` was dropped by the bootstrap, `--seed-range` by a
    # diagnostic's main, and TFM_EXPECT_CHECKPOINT was never forwarded at all -- the last one
    # meaning D18's "asserted before every launch" was an assertion of the default, not of the
    # claimed line. Empty values are NOT exported, so the box's defaults still apply.
    # Only names the box actually honours: `TFM_REQUIRE_CLEAN_TREE` is hard-exported to 1 by the
    # bootstrap, so forwarding it would be a control that cannot move. A dead entry is worse than
    # no entry, because it reads like one.
    for _passthrough in TFM_EXPECT_CHECKPOINT TFM_DATA_REF TFM_DATA_REPO \
                       TFM_CHUNK_LINES TFM_CHUNK_PAUSE TFM_CHUNK_REPEAT TFM_CHUNK_PASSES TFM_TRAIN_ROWS \
                       TFM_FAIRTEST_TARGETS TFM_FAIRTEST_ARMS TFM_FAIRTEST_SEEDS \
                       TABPFN_MODEL_PATH TABPFN_ENV_FILE HF_TOKEN HUGGINGFACE_HUB_TOKEN \
                       TABPFN_PIN SKLEARN_PIN PANDAS_PIN PYARROW_PIN CATBOOST_PIN; do
        if [ -n "${!_passthrough:-}" ]; then
            printf 'export %s=%q\n' "$_passthrough" "${!_passthrough}"
        fi
    done
    printf 'export TFM_BOOTSTRAP_B64=%q\n' "$BOOTSTRAP_B64"
    echo 'echo "$TFM_BOOTSTRAP_B64" | base64 -d | gzip -dc > /tmp/tfm-bootstrap.sh'

# Fail HERE -- locally and for free -- not as a 400 from the API after an offer was picked.
ONSTART_BYTES="$(wc -c < "$ONSTART_FILE" | tr -d ' ')"
if [ "$ONSTART_BYTES" -gt 16000 ]; then
    echo "FATAL: the generated onstart script is $ONSTART_BYTES bytes." >&2
    echo "The API caps that field at 16384 (400/3471 \"len(args) > 16384\")." >&2
    echo "Shrink the inlined payload before re-running." >&2
    exit 1
fi
    echo 'bash /tmp/tfm-bootstrap.sh'
} > "$ONSTART_FILE"
# umask 077 is set at the top of this script, so the file is already owner-only.

# NOTE: no --ssh and no --direct. We do not use either: the transport is
# --onstart + `vastai logs`, and a TEAM-context account refuses to register SSH
# keys at all (show ssh-keys -> []), so requesting SSH access buys nothing.
#
# Worse, it appears to cost something. --ssh --direct sets
#     image_runtype: ssh_direc ssh_proxy
# and three consecutive instances created that way came up with
#     intended_status: stopped
# i.e. Vast had decided they should not run, so the container never started and
# they sat in 'loading' until the ceiling killed them. That is what looked like a
# stuck image pull for three attempts. One earlier instance did reach 'running'
# with the old flags, so this is intermittent rather than deterministic -- an
# intermittent failure is all the more reason not to request a capability we
# never use.
# DEBUGGING HAZARD -- READ BEFORE USING --explain. It prints the prepared request INCLUDING the
# full `Authorization: Bearer` header: your live API key, in your terminal. It is still the fastest
# way to see which field the API rejects -- that is how 400/3471 "len(args) > 16384" was diagnosed,
# by showing the request carried the onstart file's CONTENTS rather than a path. So never run it
# where the output is shared, pasted or recorded, and rotate the key afterwards if it does run.
# The guard above is the cheaper first check and fails locally, for free.
lease_begin "$OUTDIR" "$IMAGE" || { echo "FATAL: could not write the lease record." >&2; exit 2; }
CREATE_OUT="$(vastai create instance "$OFFER_ID" \
    --image "$IMAGE" --disk "$DISK" \
    --onstart "$ONSTART_FILE" \
    --label "$LEASE_LABEL" --raw 2>&1)"
rm -f "$ONSTART_FILE"   # it held the token; do not leave it on disk
echo "$CREATE_OUT"
INSTANCE_ID="$(printf '%s' "$CREATE_OUT" | python3 -c "
import json,sys,re
m=re.search(r'\{.*\}', sys.stdin.read(), re.S)
try: print(json.loads(m.group(0)).get('new_contract','') if m else '')
except Exception: print('')
")"
[ -z "$INSTANCE_ID" ] && { echo "FATAL: no instance id in the create response." >&2; exit 2; }
lease_acquired "$INSTANCE_ID" || echo "WARNING: the lease record could not be updated; the instance id is still in hand." >&2
T_CREATE="$(date -u +%s)"
echo "instance id: $INSTANCE_ID  (billing starts now)"

# ---- 6. Wait for running ----
echo "=== 6/7 waiting for the instance ==="
HOST=""; PORT=""
# 'unknown' is NORMAL for the first ~minute after create: the API returns it
# while the instance is still being provisioned, and an empty poll just means the
# record is not readable yet. Treating those as terminal destroyed healthy
# instances on the first poll. Only 'exited' is definitively terminal; the others
# must persist past a grace period with no provisioning state to count as dead.
GRACE_SECS="${GRACE_SECS:-90}"
SAW_PROVISIONING=0
# Counts consecutive polls reporting intended_status=stopped. See the check below.
STOPPED_STREAK=0
for i in $(seq 1 60); do
    INFO="$(vastai show instance "$INSTANCE_ID" --raw 2>/dev/null)"
    # `show instance` is the only source of these facts that works for BOTH the
    # selected-offer and caller-supplied --offer-id paths.
    IFS='|' read -r STATUS HOST PORT _GN _DP _GR _CR _RL _CU _IS _MI _HI < <(printf '%s' "$INFO" | python3 -c "
import json,sys
try: d=json.load(sys.stdin)
except Exception: print('unknown' + '|' * 11); raise SystemExit
def g(*ks):
    for k in ks:
        v=d.get(k)
        if v not in (None,''): return str(v)
    return ''
print('|'.join([g('actual_status') or 'unknown', g('ssh_host'), g('ssh_port'),
                g('gpu_name','gpu_names').replace(' ','_'),
                g('dph_total'), g('gpu_ram'), g('cpu_ram'),
                g('reliability'), g('cuda_max_good'),
                g('intended_status'), g('machine_id'), g('host_id')]))
")
    [ -n "$_MI" ] && MACHINE_ID="$_MI"
    [ -n "$_HI" ] && HOST_ID="$_HI"
    [ -n "$_GN" ] && GPU_NAME="$_GN"
    [ -n "$_DP" ] && DPH="$_DP"
    [ -n "$_GR" ] && GPU_RAM="$(python3 -c "print(f'{float(\"$_GR\")/1000:.1f}')" 2>/dev/null || echo "$_GR")"
    [ -n "$_CR" ] && CPU_RAM="$(python3 -c "print(int(float(\"$_CR\")/1000))" 2>/dev/null || echo "$_CR")"
    [ -n "$_RL" ] && REL="$_RL"
    [ -n "$_CU" ] && CUDA="$_CU"
    echo "  [$i] status=$STATUS"
    # intended_status=stopped is FATAL and must be detected early, not at the
    # ceiling. Vast has decided this instance should not run, so the container is
    # never started and actual_status never leaves 'loading'. From outside that is
    # indistinguishable from a slow image pull -- which is exactly how three
    # attempts were misdiagnosed as Docker slowness. Three consecutive polls
    # (~30s) rules out a transient provisioning state, and aborts for cents
    # instead of paying the full 10-minute ceiling.
    if [ "$_IS" = "stopped" ]; then
        STOPPED_STREAK=$(( STOPPED_STREAK + 1 ))
        if [ "$STOPPED_STREAK" -ge 3 ]; then
            retry_or_die "FATAL: intended_status=stopped -- Vast will never start this container (this is NOT a slow image pull)."
        fi
    else
        STOPPED_STREAK=0
    fi
    if [ "$STATUS" = "running" ]; then
        T_RUNNING="$(date -u +%s)"
        break
    fi
    # Terminal states never become 'running' -- but only 'exited' is definitively
    # terminal. 'unknown'/'offline'/empty are normal during provisioning, so they
    # must persist past GRACE_SECS with no provisioning state to count as dead.
    case "$STATUS" in
        exited)
            retry_or_die "FATAL: container 'exited' -- it will never become running."
            ;;
        loading|created|starting|pulling|provisioning)
            SAW_PROVISIONING=1
            ;;
        unknown|offline|"")
            AGE=$(( $(date -u +%s) - T_CREATE ))
            if [ "$AGE" -ge "$GRACE_SECS" ] && [ "$SAW_PROVISIONING" -eq 0 ]; then
                retry_or_die "FATAL: instance stayed '$STATUS' for ${AGE}s with no provisioning state."
            fi
            ;;
    esac
    sleep 10
done
[ "$STATUS" = "running" ] || retry_or_die "FATAL: instance never reached 'running' (the image pull did not advance within the ceiling)."

# ---- 7. Run the pilot ----
echo "=== 7/7 running pilot ==="
RUN_RC=0

if [ "$TRANSPORT" = "ssh" ]; then
    SSH_OPTS=(-o StrictHostKeyChecking=accept-new -o ConnectTimeout=20 -o ServerAliveInterval=30)
    ssh -p "$PORT" "${SSH_OPTS[@]}" "root@$HOST" \
        "TABPFN_TOKEN='$TABPFN_TOKEN' EXPERIMENT='$EXPERIMENT' ARMS='$ARMS' DATASET='$DATASET' TRAIN_SIZE='$TRAIN_SIZE' TEST_SIZE='$TEST_SIZE' SEEDS='$SEEDS' BENCHMARK='$BENCHMARK' FAIRTEST='$FAIRTEST' TFM_RUN_STAMP='$RUN_STAMP' bash -s" \
        < "$REPO_DIR/scripts/gpu_helpers/bootstrap_pilot.sh"
    RUN_RC=$?
    # Over ssh the bootstrap's own exit status is the result (no log channel to parse).
    if [ "$RUN_RC" -eq 0 ]; then
        RUN_OUTCOME="ran"
        RUN_OUTCOME_REASON="ssh exit 0"
    elif [ "$RUN_RC" -eq 2 ] || [ "$RUN_RC" -eq 3 ]; then
        RUN_OUTCOME="refused"
        RUN_OUTCOME_REASON="ssh exit rc=$RUN_RC"
    else
        RUN_OUTCOME="failed"
        RUN_OUTCOME_REASON="ssh exit rc=$RUN_RC"
    fi
else
    # The bootstrap already started at container boot via --onstart, so there is
    # nothing to launch here: watch the container log until it reports completion.
    echo "running via: --onstart (bootstrap began at container boot)"
    : > $RUN_OUT
    BOOTSTRAP_DONE=0
    EMPTY_STREAK=0
    LAST_ITER=""
    SUSPEND_GAPS=0
    # The ceiling is a DURATION, not a poll count (#701). The loop used to run
    # `POLL_MINUTES * 3` iterations, and a real iteration takes ~13.5 s (a poll plus its sleep),
    # so `--poll-minutes 210` ended after 142 minutes. On 2026-11-21 that cut the window while
    # the fits were still running: the box was kept (correct) and the capture had to be recovered
    # by re-emit. `TFM_POLL_DEADLINE_SECS` overrides the duration for tests and canaries.
    POLL_DEADLINE_SECS="${TFM_POLL_DEADLINE_SECS:-$(( POLL_MINUTES * 60 ))}"
    POLL_SECONDS="${TFM_POLL_SECONDS:-10}"
    POLL_DEADLINE=$(( $(date -u +%s) + POLL_DEADLINE_SECS ))
    echo "  ceiling: ${POLL_DEADLINE_SECS}s of wall clock (${POLL_MINUTES} min)"
    # #433: a box that stops advancing must not bill to the ceiling. Two bounds, because the two
    # measured failures are different: a clone that hung for 28 minutes before the first marker,
    # and a run that stalls after it. 0 disables either.
    STALL_MINUTES="${STALL_MINUTES:-15}"
    BOOT_MINUTES="${BOOT_MINUTES:-30}"
    # Seconds, so a test can watch the bound fire without waiting fifteen minutes.
    STALL_SECONDS="${STALL_SECONDS:-$(( STALL_MINUTES * 60 ))}"
    BOOT_SECONDS="${BOOT_SECONDS:-$(( BOOT_MINUTES * 60 ))}"
    STALL_LABEL="${STALL_MINUTES} min"
    [ "$STALL_SECONDS" -lt 60 ] && STALL_LABEL="${STALL_SECONDS}s"
    BOOT_LABEL="${BOOT_MINUTES} min"
    [ "$BOOT_SECONDS" -lt 60 ] && BOOT_LABEL="${BOOT_SECONDS}s"
    LOG_SIZE=-1
    STALL_SINCE=""
    SAW_MARKER=0
    MARKER_SEEN_AT=""
    GPU_BUSY=0
    ABORT_RELEASE=0
    ABORT_REASON=""
    # #433: abort on a box that is not working. The release decision is separate from the abort:
    # a capture already emitted is paid work, and --fairtest reemit can bring it back, so that box
    # is KEPT. A box with no capture is released, because keeping it buys nothing.
    stall_abort() {
        ABORT_REASON="$1"
        RUN_RC=1
        fail_outcome "$1"
        echo "WARNING: $1" >&2
        if grep -aqE '^########## EMIT |^__ARTIFACTS_INFO__' "$RUN_OUT" 2>/dev/null; then
            KEEP=1
            ABORT_RELEASE=0
            echo "         A capture is on the box (an EMIT/ARTIFACTS marker is in the log), so it is" >&2
            echo "         KEPT for --fairtest reemit. It BILLS until destroyed." >&2
        else
            ABORT_RELEASE=1
            echo "         No capture had been emitted, so the box is released (#433)." >&2
        fi
    }
    i=0
    while [ "$(date -u +%s)" -lt "$POLL_DEADLINE" ]; do
        i=$(( i + 1 ))
        # The launch's own checkout can disappear mid-run (it did on 2026-11-21 when a worktree
        # was pruned): every merge then failed with "No such file" for ten minutes while the box
        # billed. Refuse before the next merge instead of polling on.
        if [ ! -f "$REPO_DIR/scripts/gpu_helpers/collect_chunks.py" ]; then
            echo "FATAL: the launch's checkout at $REPO_DIR is gone; it cannot merge or verify the" >&2
            echo "       payload. The box is released. Re-run from a clone that nothing prunes." >&2
            ABORT_RELEASE=1
            RUN_RC=1
            fail_outcome "the launch's checkout at $REPO_DIR vanished"
            break
        fi
        NOW_S="$(date -u +%s)"
        if [ -n "$LAST_ITER" ]; then
            GAP_S=$(( NOW_S - LAST_ITER ))
            if [ "$GAP_S" -gt 180 ]; then
                SUSPEND_GAPS=$(( SUSPEND_GAPS + 1 ))
                echo "  WARNING: ${GAP_S}s between polls -- this machine was suspended, and any" >&2
                echo "           chunk emitted during that gap is gone. Use caffeinate -dimsu." >&2
            fi
        fi
        LAST_ITER="$NOW_S"
        # A huge --tail (200000) silently returns NOTHING; with stderr discarded
        # that looks identical to "not finished yet", so the loop ran its entire
        # 60-minute ceiling while the instance billed -- and the repeat poll cost
        # real money. So the tail must be bounded -- but big enough for the payload.
        #
        # 20000 is the compromise. The artifact payload now carries EVERY ARM'S
        # PREDICTIONS (PR-2): ~250 tagged lines for a single split, but ~3,800 for a
        # 3-seed x 5-fold run, against a 5000-line window that would truncate it. The
        # box declares its payload's line count and sha256, and the receiver refuses a
        # short read, so a mis-sized window now fails loudly instead of silently.
        # Do not raise this to the 200000 range that caused the original leak.
        # BOUNDED (#566). The CLI retries internally for minutes when its S3 result is not
        # ready, and one measured poll was in flight for 13 minutes while the window moved past
        # three chunks. A poll that cannot answer in POLL_TIMEOUT seconds is killed and retried.
        : > $LOG_NEXT
        vastai logs "$INSTANCE_ID" --tail "${POLL_TAIL:-20000}" > $LOG_NEXT 2> "$LAUNCH_TMP/log_err.txt" &
        POLL_PID=$!
        POLL_WAITED=0
        while kill -0 "$POLL_PID" 2>/dev/null && [ "$POLL_WAITED" -lt "$POLL_TIMEOUT" ]; do
            sleep 2
            POLL_WAITED=$(( POLL_WAITED + 2 ))
        done
        if kill -0 "$POLL_PID" 2>/dev/null; then
            kill "$POLL_PID" 2>/dev/null
            POLL_TIMEOUTS=$(( POLL_TIMEOUTS + 1 ))
            echo "  WARNING: log poll exceeded ${POLL_TIMEOUT}s (${POLL_TIMEOUTS} so far); retrying" >&2
        fi
        wait "$POLL_PID" 2>/dev/null
        ERR="$(head -c 200 "$LAUNCH_TMP/log_err.txt" 2>/dev/null)"
        if [ -s $LOG_NEXT ]; then
            cp $LOG_NEXT $RUN_OUT
            EMPTY_STREAK=0
            # A capture payload scrolls out of a single window, so each poll is merged by chunk
            # sequence into an accumulator instead of replacing the previous one.
            if [ "$PRIMARY_MODE" = 1 ]; then
                python3 "$REPO_DIR/scripts/gpu_helpers/collect_chunks.py" merge \
                    --window $LOG_NEXT --state "$CHUNKS_DIR" 2>&1 | tail -1
            fi
        else
            EMPTY_STREAK=$(( EMPTY_STREAK + 1 ))
            if [ "$EMPTY_STREAK" -eq 3 ]; then
                echo "  WARNING: log capture empty 3x -- $(printf '%s' "$ERR" | cut -c1-80)" >&2
            fi
        fi
        # #433: what counts as progress. The runner prints NOTHING while it fits -- measured
        # 14.7 min per target for the gate's frame and 300 min for the 400-fit one -- so log bytes
        # alone would call a healthy fit a stall and destroy the box minutes into its first target.
        # A busy GPU is progress too. Measured 2026-11-21: a hung `git clone` shows neither a new
        # line nor a busy GPU.
        NEW_SIZE=$(wc -c < "$RUN_OUT" 2>/dev/null || echo 0)
        GPU_UTIL="$(vastai show instance "$INSTANCE_ID" --raw 2>/dev/null | python3 -c '
import json, sys
try:
    print(int(float(json.load(sys.stdin).get("gpu_util") or 0)))
except Exception:
    print(0)' 2>/dev/null)"
        case "$GPU_UTIL" in ''|*[!0-9]*) GPU_UTIL=0 ;; esac
        [ "$GPU_UTIL" -ge 5 ] && GPU_BUSY=1
        if [ "$NEW_SIZE" != "$LOG_SIZE" ] || [ "$GPU_BUSY" -eq 1 ]; then
            LOG_SIZE=$NEW_SIZE
            GPU_BUSY=0
            STALL_SINCE=""
        elif [ -z "$STALL_SINCE" ]; then
            STALL_SINCE=$(date -u +%s)
        fi
        grep -aq '^##########' "$RUN_OUT" 2>/dev/null && SAW_MARKER=1
        if [ "$SAW_MARKER" -eq 1 ] && [ -z "$MARKER_SEEN_AT" ]; then
            # The stall window starts AT the first marker, as #433 specifies. A quiet bootstrap
            # before it is the bootstrap bound's business, not the stall bound's.
            MARKER_SEEN_AT=$(date -u +%s)
            STALL_SINCE=""
        fi
        NOW_S=$(date -u +%s)
        if [ "$SAW_MARKER" -eq 1 ] && [ "$STALL_SECONDS" -gt 0 ] && [ -n "$STALL_SINCE" ] \
           && [ $(( NOW_S - STALL_SINCE )) -ge "$STALL_SECONDS" ]; then
            stall_abort "the box has written nothing and its GPU has been idle for >= ${STALL_LABEL} after its first marker"
            break
        fi
        if [ "$SAW_MARKER" -eq 0 ] && [ "$BOOT_SECONDS" -gt 0 ] \
           && [ $(( NOW_S - T_RUNNING )) -ge "$BOOT_SECONDS" ]; then
            stall_abort "no bootstrap marker within ${BOOT_LABEL} of the container starting (a hung clone or image step)"
            break
        fi
        if grep -q "BOOTSTRAP FINISHED" $RUN_OUT 2>/dev/null; then
            BOOTSTRAP_DONE=1
            break
        fi
        # Surface progress without flooding: the most recent milestone line.
        PROG="$(grep -aE '^##########|PILOT RESULTS|ROC=|EXITED rc=' $RUN_OUT 2>/dev/null | tail -1)"
        [ -n "$PROG" ] && echo "  [$i] $PROG"
        # Shorter than the old 20s because each poll now answers in ~5s: a chunk stays inside an
        # 8,000-line window for about five chunk-blocks, and more polls per window is free.
        sleep "$POLL_SECONDS"
    done
    if [ "$BOOTSTRAP_DONE" = "1" ]; then
        # The terminal result is the only thing that says what happened (#425). Missing,
        # unrecognised, or non-zero is a failure -- fail closed rather than trusting the poll.
        RESULT_LINE="$(grep -a '^########## BOOTSTRAP RESULT ' "$RUN_OUT" 2>/dev/null | tail -1)"
        RESULT_COUNT="$(grep -ac '^########## BOOTSTRAP RESULT ' "$RUN_OUT" 2>/dev/null || true)"
        if [ "${RESULT_COUNT:-0}" -gt 1 ]; then
            RUN_RC=1
            RUN_OUTCOME="failed"
            RUN_OUTCOME_REASON="multiple terminal result markers in the log (fail closed)"
            echo "REFUSING: multiple bootstrap result markers in the log (fail closed)." >&2
        elif [ -z "$RESULT_LINE" ]; then
            RUN_RC=1
            RUN_OUTCOME="failed"
            RUN_OUTCOME_REASON="no terminal result marker in the log (fail closed)"
            echo "REFUSING: the box reported BOOTSTRAP FINISHED with no terminal result marker." >&2
        elif printf '%s\n' "$RESULT_LINE" | grep -Eq '^########## BOOTSTRAP RESULT outcome=(ran|refused|failed) rc=[0-9][0-9]* reason=.* ##########$'; then
            RESULT_OUTCOME="$(printf '%s\n' "$RESULT_LINE" | sed -E 's/^########## BOOTSTRAP RESULT outcome=([a-z]+) rc=.*$/\1/')"
            RESULT_RC="$(printf '%s\n' "$RESULT_LINE" | sed -E 's/^.* rc=([0-9]+) reason=.*$/\1/')"
            RESULT_REASON="$(printf '%s\n' "$RESULT_LINE" | sed -E 's/^.* reason=(.*) ##########$/\1/')"
            if [ "$RESULT_OUTCOME" = "ran" ] && [ "$RESULT_RC" = "0" ]; then
                RUN_OUTCOME="ran"
                RUN_OUTCOME_REASON="$RESULT_REASON"
                echo "bootstrap outcome: ran (rc=0)"
            else
                RUN_RC=1
                if [ "$RESULT_OUTCOME" = "ran" ]; then
                    RUN_OUTCOME="failed"
                    RUN_OUTCOME_REASON="result claimed ran but rc=${RESULT_RC}: ${RESULT_REASON}"
                else
                    RUN_OUTCOME="$RESULT_OUTCOME"
                    RUN_OUTCOME_REASON="$RESULT_REASON"
                fi
                echo "REFUSING: bootstrap reported outcome=${RESULT_OUTCOME} rc=${RESULT_RC}: ${RESULT_REASON}" >&2
            fi
        else
            RUN_RC=1
            RUN_OUTCOME="failed"
            RUN_OUTCOME_REASON="unrecognised terminal result marker: $RESULT_LINE"
            echo "REFUSING: unrecognised bootstrap result marker (fail closed): $RESULT_LINE" >&2
        fi
    fi
    if [ "$BOOTSTRAP_DONE" != "1" ] && [ "$ABORT_RELEASE" -ne 1 ]; then
        echo "WARNING: bootstrap did not report BOOTSTRAP FINISHED within ${POLL_MINUTES} min." >&2
        echo "         The instance is about to be destroyed and the box ships its payload only on" >&2
        echo "         completion, so this batch's compute is being discarded. Re-run with fewer" >&2
        echo "         seeds, or --poll-minutes N above the measured runtime." >&2
        RUN_RC=1
        fail_outcome "bootstrap did not report BOOTSTRAP FINISHED within ${POLL_MINUTES} min"
    fi
    if [ "$PRIMARY_MODE" = 1 ]; then
        # A capture arrives in chunks because no single window can hold it. Assemble here; a
        # chunk that never arrived is refused below by the verifier (exit 8), which is also
        # where the instance is kept -- so this reports the gap and leaves the teardown to the
        # one path that knows what a refused payload costs.
        if python3 "$REPO_DIR/scripts/gpu_helpers/collect_chunks.py" assemble \
            --state "$CHUNKS_DIR" --out "$ARTIFACTS_RAW"; then
            mkdir -p "$OUTDIR/runs/$RUN_STAMP" 2>/dev/null
            cp "$ARTIFACTS_RAW" "$OUTDIR/runs/$RUN_STAMP/artifacts.raw" 2>/dev/null || true
        else
            echo "REFUSING: the capture payload is incomplete -- not every emitted chunk arrived." >&2
            # Keep the chunks that DID arrive: a refused batch is debuggable only if its partial
            # transfer survives the launch's cleanup trap (#570).
            mkdir -p "$OUTDIR/runs/$RUN_STAMP" 2>/dev/null
            cp -R "$CHUNKS_DIR" "$OUTDIR/runs/$RUN_STAMP/chunks" 2>/dev/null || true
            : > "$ARTIFACTS_RAW"
            RUN_RC=1
            fail_outcome "capture payload incomplete"
        fi
    fi
    echo "--- log tail ---"
    tail -40 $RUN_OUT
fi

BOOTSTRAP_RC="$RUN_RC"
T_END="$(date -u +%s)"

# ---- pull artifacts ----
echo "=== pulling artifacts ==="
# Artifacts land under the RUN ID, not directly under the output root. Without this, a second run on the
# same dataset overwrites the first run's predictions and meta files, and a commit then silently
# supersedes the previous experiment in the tree -- leaving it only in git history, where nobody looks.
# Records stay at $OUTDIR (one record per run, keyed by run id); only artifacts move under runs/<id>/.
RUN_OUTDIR="$OUTDIR/runs/$RUN_STAMP"
mkdir -p "$RUN_OUTDIR"
# Each mode writes its own tree on the box: pilot artifacts under outputs/finetune/pilot, a
# benchmark measurement under outputs/benchmark. The onstart transport ships through the log
# and needs no choice here; the ssh transport copies a directory, so it must name the right one.
if [ -n "$BENCHMARK" ]; then PULL_SUBDIR="outputs/benchmark"; elif [ -n "$FAIRTEST" ]; then PULL_SUBDIR="outputs/fairtest"; else PULL_SUBDIR="outputs/finetune/pilot"; fi
if [ "$TRANSPORT" = "ssh" ]; then
    scp -P "$PORT" -o StrictHostKeyChecking=accept-new -r \
        "root@$HOST:/workspace/tfm/$PULL_SUBDIR/*" \
        "$RUN_OUTDIR/" || \
        echo "WARNING: scp failed -- re-run with --keep" >&2
    # The ssh transport pulls files directly, so there is nothing to unpack -- but the
    # batch still has to prove it is the batch that was asked for. Skipping verification
    # here left the whole check absent on one of the two transports.
    VERIFY_SOURCE=(--verify-only --raw /dev/null)
else
    # The bootstrap printed its payload between markers on stdout, so the container
    # log -- already captured in $RUN_OUT -- IS the transfer channel.
    # (`vastai execute` cannot read files; it only runs ls/rm/du.)
    #
    # EXCEPT in primary mode, where ARTIFACTS_RAW is the CHUNKS already merged across polls:
    # copying the last window over it would discard every chunk that had scrolled out, and
    # verification would then refuse four captures that had in fact all arrived.
    if [ "$PRIMARY_MODE" = 1 ]; then
        VERIFY_SOURCE=(--raw "$ARTIFACTS_RAW")
    else
        VERIFY_SOURCE=(--raw "$LOG_WINDOW_RAW")
        cp $RUN_OUT $LOG_WINDOW_RAW 2>/dev/null || : > $LOG_WINDOW_RAW
    fi
fi
# The seeds this launch was GIVEN, not the ones the box says it ran. Without this
# comparison a batch that wrote another launch's range reports `verified=24` and
# exits 0 -- the payload is genuine, just somebody else's (#429).
# The `[@]+...` form, not `"${SEED_ARGS[@]}"`: on macOS's bash 3.2 an empty array
# expanded under `set -u` is an unbound-variable error, and an unseeded launch has
# exactly that shape.
SEED_ARGS=()
if [ -n "$SEEDS" ]; then SEED_ARGS=(--expect-seeds "$SEEDS"); fi
# A benchmark payload carries a measurement, not predictions: the verifier checks the record
# itself (its shape and its wall time) rather than reporting zero verified predictions (#528).
MODE_ARGS=()
if [ -n "$BENCHMARK" ]; then MODE_ARGS=(--expect-measurement); fi
if [ "$PRIMARY_MODE" = 1 ]; then
    # One payload block per target, restored into results/<run id> so the citation check can
    # read them (#564).
    MODE_ARGS=(--expect-captures "$EXPECT_CAPTURES")
elif [ -n "$FAIRTEST" ]; then MODE_ARGS=(--expect-gate); fi
VERIFY_DEST="$RUN_OUTDIR"
[ "$PRIMARY_MODE" = 1 ] && VERIFY_DEST="$CAPTURE_DEST"
python3 "$REPO_DIR/scripts/gpu_helpers/verify_artifacts.py" \
    "${VERIFY_SOURCE[@]}" \
    --dest "$VERIFY_DEST" \
    "${SEED_ARGS[@]+"${SEED_ARGS[@]}"}" \
    "${MODE_ARGS[@]+"${MODE_ARGS[@]}"}"
ART_RC=$?
case "$ART_RC" in
    0) : ;;
    3) echo "WARNING: no usable artifact payload in the container log" >&2
       echo "         log captured at $RUN_OUT; use --keep to inspect" >&2 ;;
    4) echo "WARNING: the payload was present but incomplete - see above" >&2
       echo "         log captured at $RUN_OUT" >&2 ;;
    5) echo "REFUSING: predictions arrived but failed hash verification." >&2
       echo "          The run's metrics are NOT recomputable from these files, and a" >&2
       echo "          batch whose evidence cannot be trusted does not ship." >&2
       RUN_RC=1 ;;
    6) echo "REFUSING: the batch did not write the seeds it was asked for." >&2
       echo "          Evidence kept at $RUN_OUTDIR for inspection; do not publish" >&2
       echo "          from it and do not retry into the same range." >&2
       RUN_RC=1 ;;
    7) echo "REFUSING: the run's payload did not arrive intact." >&2
       echo "          A benchmark measurement, or a gate summary, is the whole point" >&2
       echo "          of the launch; a run without it measured nothing and does not ship." >&2
       echo "          Log kept at $RUN_OUT; use --keep to inspect." >&2
       RUN_RC=1 ;;
    8) echo "REFUSING: the capture payload arrived but is not capturable." >&2
       echo "          A capture the citation check refuses is not evidence: the run's" >&2
       echo "          record would cite an id whose results/ tree cannot be re-derived." >&2
       echo "          Blocks and reasons are above." >&2
       RUN_RC=1 ;;
    *) echo "WARNING: artifact verification exited $ART_RC" >&2 ;;
esac
if [ "$ART_RC" -ge 5 ] && [ "$ART_RC" -le 8 ]; then
    fail_outcome "artifact verification refused (rc=$ART_RC)"
fi
# A fair-test capture is an hour of paid fits, so a refused transfer keeps the instance rather
# than destroying the evidence with the fault (#564).
if [ "$PRIMARY_MODE" = 1 ] && [ "$ART_RC" -ne 0 ] && [ "$ABORT_RELEASE" -ne 1 ]; then
    KEEP=1
    echo "KEEPING the instance ($INSTANCE_ID): the fits are still on the box, and the transfer" >&2
    echo "can be retried with --keep and a bigger --poll-minutes. It BILLS until destroyed." >&2
fi
if [ "$ABORT_RELEASE" -eq 1 ] && [ "$KEEP" -eq 1 ]; then
    echo "--keep: NOT destroying $INSTANCE_ID despite the abort; it BILLS until destroyed." >&2
elif [ "$ABORT_RELEASE" -eq 1 ]; then
    echo "RELEASING the instance ($INSTANCE_ID): this launch was aborted for lack of progress and" >&2
    echo "no capture had been emitted. See #433." >&2
fi
# A benchmark or fair-test launch exists to return its payload, so EVERY non-zero verification
# outcome means the run produced nothing usable -- including an incomplete payload (4) and a
# verifier crash (1), which the pilot path can afford to warn about because its artifacts are
# inspected later. Do not let a paid run exit 0 without a verified payload.
if { [ -n "$BENCHMARK" ] || [ -n "$FAIRTEST" ]; } && [ "$ART_RC" -ne 0 ]; then
    echo "REFUSING: the $([ -n "$BENCHMARK" ] && echo benchmark || echo fair-test) payload did not arrive intact (rc=$ART_RC)." >&2
    RUN_RC=1
    fail_outcome "payload did not arrive intact (rc=$ART_RC)"
fi

echo
echo "=== done (rc=$RUN_RC) ==="
ls -l "$OUTDIR" 2>/dev/null | head -20
# Exit with the run's status, not `ls`'s. A launcher that printed `rc=1` and then exited 0
# is how a refused batch looked like a success to everything downstream (#429).
exit "$RUN_RC"
