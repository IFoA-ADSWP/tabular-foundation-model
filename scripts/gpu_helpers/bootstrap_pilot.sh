#!/bin/bash
# Bootstrap the fine-tuning pilot on a plain GPU VM (Vast.ai, Lambda, EC2...).
#
# Usage:
#   export TABPFN_TOKEN="pk_..."
#   ssh -p <PORT> root@<IP> "TABPFN_TOKEN=$TABPFN_TOKEN bash -s" < scripts/gpu_helpers/bootstrap_pilot.sh
#
# or, already on the box:
#   TABPFN_TOKEN=pk_... bash bootstrap_pilot.sh
#
# To time one benchmark fit instead of running arms (#528):
#   TABPFN_TOKEN=pk_... BENCHMARK=regressor-fit bash bootstrap_pilot.sh
#
# Unlike the Colab launcher this does NOT detach: over SSH you keep the
# terminal, so blocking is correct and simpler. The per-arm subprocess
# isolation is kept -- on the 12 GB CPU runtime a fine-tuning OOM SIGKILLed
# the interpreter and took the whole batch with it.
#
# Deliberately does NOT use requirements.txt: it pins numpy>=1.24,<2, which
# has no cp313 wheels, so pip compiles numpy from source (~20 min).

set -uo pipefail

: "${TABPFN_TOKEN:?Set TABPFN_TOKEN before running}"

BRANCH="${BRANCH:-main}"   # the box must run the reviewed code, not a stale branch
REPO="https://github.com/IFoA-ADSWP/tabular-foundation-model.git"
WORKDIR="${WORKDIR:-/workspace/tfm}"
EXPERIMENT="${EXPERIMENT:-}"   # empty = no declared experiment (#238)
ARMS="${ARMS:-}"   # empty + no experiment: the four committed arms below
DATASET="${DATASET:-}"   # empty = every registered dataset
TRAIN_SIZE="${TRAIN_SIZE:-}"   # empty = the runner's own default
TEST_SIZE="${TEST_SIZE:-}"
# Empty = the runner's own DEFAULT_SEED. Forwarded, never defaulted here: the record must
# state the seed that actually ran, and the runner is the only thing that knows it. Accepts
# the runner's own format -- a comma-separated list -- so a two-seed replication is one run.
SEEDS="${SEEDS:-}"
# A benchmark MODE instead of the pilot's arms (#528). Empty = arms. `regressor-fit` runs one
# timed fine-tune through scripts/benchmarks/benchmark_regressor_fit.py and returns its record
# through the artifact channel below. The mode owns the frame (10,000 rows x 30 epochs of
# freMTPL2freq:ClaimNb), so the launcher forwards it alone -- see the refusal in section 3c.
BENCHMARK="${BENCHMARK:-}"
# A fair-test MODE instead of arms or a benchmark (#555). `gate` runs the resolution gate: the raw
# Arm on five folds of the four targets, and returns only the per-target MDE summary. The fair test
# itself does not run through this mode.
FAIRTEST="${FAIRTEST:-}"

# A real run must record a commit_sha that describes the code that ran. The tree is a
# fresh clone here, so any modification is a genuine provenance problem. Untracked files
# (the data and artefacts this very script writes) are deliberately NOT counted.
export TFM_REQUIRE_CLEAN_TREE=1

TABPFN_PIN="${TABPFN_PIN:-tabpfn==8.5.0}"
# Reproducibility pins (see the install step for why). Override any of these to
# reproduce a specific run's environment exactly.
SKLEARN_PIN="${SKLEARN_PIN:-scikit-learn==1.9.1}"
PANDAS_PIN="${PANDAS_PIN:-pandas>=2.2,<3}"
PYARROW_PIN="${PYARROW_PIN:-pyarrow>=15,<20}"
CATBOOST_PIN="${CATBOOST_PIN:-catboost>=1.2,<2}"

echo "============================================================"
echo "BOOTSTRAP — branch=$BRANCH experiment=${EXPERIMENT:-none} arms=$ARMS workdir=$WORKDIR"
echo "============================================================"

# ---- 0. Always emit the completion/result markers, on EVERY exit path (#425) ----
# The runner polls for BOOTSTRAP FINISHED; without it an aborted bootstrap looks slow and
# bills out the ceiling (a 60-minute leak). A trap makes both markers structural.
_BOOTSTRAP_DONE=0
BOOTSTRAP_REASON=""
finish() {
    local rc=$?
    local o=failed r="exited rc=$rc"
    [ "$_BOOTSTRAP_DONE" -eq 1 ] && return 0
    _BOOTSTRAP_DONE=1
    case "$rc" in 0) o=ran; r=completed ;; 2|3) o=refused ;; esac
    echo
    echo "########## BOOTSTRAP RESULT outcome=$o rc=$rc reason=${BOOTSTRAP_REASON:-$r} ##########"
    echo "BOOTSTRAP FINISHED"
}
trap finish EXIT

# ---- 0b. Validate the mode BEFORE the paid work ----
# Deliberately after the completion trap and before the GPU check, deps and weight fetch: a
# typo, or a launch that names a frame alongside a mode, must still emit BOOTSTRAP FINISHED
# (or the launcher polls out its whole ceiling and destroys the instance) but must not install
# dependencies or download a checkpoint first. These are the same two checks the launcher makes
# for free; this copy is authoritative when the script is run directly on a box.
if [ -n "$BENCHMARK" ]; then
    case "$BENCHMARK" in
        regressor-fit) ;;
        *) echo "FATAL: unknown BENCHMARK '$BENCHMARK' (known: regressor-fit)." >&2
           exit 2 ;;
    esac
    if [ -n "$EXPERIMENT" ] || [ -n "$ARMS" ] || [ -n "$DATASET" ] || [ -n "$TRAIN_SIZE" ] \
       || [ -n "$TEST_SIZE" ] || [ -n "$SEEDS" ]; then
        echo "FATAL: BENCHMARK=$BENCHMARK owns the frame; drop EXPERIMENT/ARMS/DATASET/" >&2
        echo "       TRAIN_SIZE/TEST_SIZE/SEEDS rather than have them silently ignored." >&2
        exit 2
    fi
fi

if [ -n "$FAIRTEST" ]; then
    case "$FAIRTEST" in
        gate|primary) ;;
        *) echo "FATAL: unknown FAIRTEST '$FAIRTEST' (known: gate, primary)." >&2
           exit 2 ;;
    esac
    if [ -n "$BENCHMARK" ]; then
        echo "FATAL: FAIRTEST and BENCHMARK are different modes; set one." >&2
        exit 2
    fi
    if [ -n "$EXPERIMENT" ] || [ -n "$ARMS" ] || [ -n "$DATASET" ] || [ -n "$TRAIN_SIZE" ] \
       || [ -n "$TEST_SIZE" ] || [ -n "$SEEDS" ]; then
        echo "FATAL: FAIRTEST=$FAIRTEST owns the frame; drop EXPERIMENT/ARMS/DATASET/" >&2
        echo "       TRAIN_SIZE/TEST_SIZE/SEEDS rather than have them silently ignored." >&2
        exit 2
    fi
fi

# ---- 1. Verify the GPU BEFORE spending time or money ----
echo "--- GPU check ---"
if command -v nvidia-smi >/dev/null 2>&1; then
    nvidia-smi --query-gpu=name,memory.total,driver_version \
               --format=csv,noheader || true
else
    echo "FATAL: nvidia-smi not found — this is not a GPU box." >&2
    exit 2
fi

# ---- 2. Clone ----
mkdir -p "$(dirname "$WORKDIR")"
if [ -d "$WORKDIR/.git" ]; then
    echo "--- existing clone, fetching ---"
    git -C "$WORKDIR" fetch origin "$BRANCH"
    git -C "$WORKDIR" checkout "$BRANCH"
    git -C "$WORKDIR" reset --hard "origin/$BRANCH"
else
    echo "--- cloning ---"
    git clone --branch "$BRANCH" "$REPO" "$WORKDIR" || exit 2
# PIN TO THE EXACT COMMIT THE LAUNCHER RAN. A branch name is a moving target: the box cloned a stale
# default and silently ran code whose arm registry held the FIRST PILOT's arms, so three ladder arms
# died as unknown arguments while the run reported rc=0. The launcher now passes the commit it
# resolved locally, and the box checks that out -- so "the code that ran" is a fact, not a hope.
if [ -n "${TFM_COMMIT_SHA:-}" ]; then
    git -C "$WORKDIR" checkout -q "$TFM_COMMIT_SHA" || {
        echo "FATAL: the box cannot check out $TFM_COMMIT_SHA -- refusing to run different code" >&2
        exit 2
    }
    echo "pinned to commit $TFM_COMMIT_SHA ($(git -C "$WORKDIR" log -1 --format=%s | cut -c1-60))"
fi
fi
cd "$WORKDIR" || exit 2

# ---- 2b. Already sealed: re-emit, never re-fit (#568). Work is in reemit_on_box.sh (16 KB ceiling).
# 0 = this launch is fully sealed and now on the wire; 1 = not sealed (fit as usual); 2 = the
# emission failed, and fitting would pay twice for what the box already has.
if [ "$FAIRTEST" = "primary" ] && [ -f scripts/gpu_helpers/reemit_on_box.sh ]; then
    bash scripts/gpu_helpers/reemit_on_box.sh; _reemit=$?
    [ "$_reemit" -eq 0 ] && exit 0
    [ "$_reemit" -eq 2 ] && { BOOTSTRAP_REASON="reemit failed"; exit 1; }
fi

# ---- 3. Dependencies ----
# torch is NOT listed: the PyTorch image ships a CUDA build and reinstalling
# risks swapping it for a CPU wheel.
echo "--- installing deps ($TABPFN_PIN $SKLEARN_PIN $PANDAS_PIN) ---"
# PINS. This line used to be `pip install -q --upgrade "$TABPFN_PIN" scikit-learn
# pandas pyarrow catboost`, which let every unpinned dependency float. Two runs months
# apart could then differ in scikit-learn or pandas with nothing to notice it -- and
# those two change RESULTS, not just log lines: sklearn supplies the split, the scaler,
# LogisticRegression and the metrics; pandas builds the feature matrix itself.
#
# tabpfn and scikit-learn are pinned to what the pilot actually ran (evidenced in its
# recorded versions). pandas / pyarrow / catboost are BOUNDED rather than pinned,
# because the pilot never recorded their exact versions -- `_runtime_versions()` records
# them per run now, so the first real run establishes the exact pins to adopt. Bounding
# is not reproduction-grade; recording plus a bound is strictly better than floating.
python3 -m pip install -q "$TABPFN_PIN" "$SKLEARN_PIN" "$PANDAS_PIN" \
    "$PYARROW_PIN" "$CATBOOST_PIN" || exit 2

echo "--- verifying torch sees the GPU ---"
if ! python3 -c "
import sys, torch
if not torch.cuda.is_available():
    sys.exit('FATAL: torch.cuda.is_available() is False — refusing to run on CPU.')
cap = torch.cuda.get_device_capability(0)
name = torch.cuda.get_device_name(0)
print('torch', torch.__version__, '| cuda', torch.version.cuda, '|', name)
print('  compute capability sm_%d%d | build archs: %s'
      % (cap[0], cap[1], ' '.join(torch.cuda.get_arch_list())))
# is_available() checks the DRIVER, not whether this build carries kernels for the card. A
# Blackwell card on a cu124 build passes is_available(), then dies at the first kernel with
# 'no kernel image is available' — after the deps and the weights were paid for. Measured
# 2026-11-11: RTX PRO 4000 sm_120 on a cu124 image, \$0.0226 for a run that never fitted (#528).
# Launch a real kernel here, where failing costs nothing.
try:
    a = torch.ones((8, 8), device='cuda')
    float((a @ a).sum())
except Exception as e:
    sys.exit('FATAL: this torch build cannot run a kernel on %s (sm_%d%d): %s: %s. '
             'Use an image tier whose CUDA matches the card (CUDA=13.0 selects cu128).'
             % (name, cap[0], cap[1], type(e).__name__, e))
print('  CUDA kernel test OK')
"; then
    echo "FATAL: CUDA unavailable to torch. Stopping before doing CPU work on a paid GPU." >&2
    exit 2
fi

# ---- 3a. Get the gated weights, ONCE, explicitly (PR-9) ----
# The licence check lives inside TabPFN's weight-download path and fires only on a
# CACHE MISS: when the .ckpt is already on disk the library returns early and never
# calls ensure_license_accepted. So fetching the weights here, as one explicit step,
# means (a) the token is used exactly once per instance rather than implicitly inside
# the first arm's fit(), (b) a failure is loud and early instead of reading like a
# model error, and (c) the resolved checkpoint is hashed for the run manifest -- the
# weights ID the runbook requires, recorded rather than inferred.
#
# This step is an OPTIMISATION, not the gate. The preflight below stays authoritative:
# if this fetch fails we still run the preflight, because the library's own path may
# succeed where ours did not (different auth resolution). Only a positive "cached"
# result changes control flow, by skipping the preflight entirely.
echo "--- fetching gated TabPFN weights (PR-9) ---"
WEIGHTS_OUT="$(python3 scripts/gpu_helpers/fetch_weights.py 2>/dev/null)"
WEIGHTS_RC=$?
WEIGHTS_JSON="$(printf '%s\n' "$WEIGHTS_OUT" | awk '/^__WEIGHTS_JSON__$/{f=1;next} f')"
WEIGHTS_CACHED="false"
case "$WEIGHTS_JSON" in
    *'"cached": true'*) WEIGHTS_CACHED="true" ;;
esac
if [ -n "$WEIGHTS_JSON" ]; then
    printf '%s\n' "$WEIGHTS_JSON" | sed 's/^/    /'
    # Persist it for the run manifest. The checkpoint's sha256 is the difference between
    # "the right weights were used" (what a filename asserts) and "these exact bytes were
    # used" (what a re-run needs). Without this it stops at the log and never reaches the
    # audit record -- and the box's checkpoint filename alone cannot prove which weights ran.
    printf '%s\n' "$WEIGHTS_JSON" > /tmp/tfm_weights.json
    export TFM_WEIGHTS_MANIFEST=/tmp/tfm_weights.json
else
    echo "    WARNING: fetch_weights.py produced no parseable JSON (rc=$WEIGHTS_RC)" >&2
fi
if [ "$WEIGHTS_CACHED" = "true" ]; then
    echo "    weights already cached -- the licence gate will NOT fire for this run"
else
    echo "    weights not cached (rc=$WEIGHTS_RC) -- falling through to the preflight"
fi
# The model line this launch claims, asserted by run_pilot.py before any arm runs. `auto` is
# resolved by the installed package, so moving TABPFN_PIN changes what loads while the record
# still says `auto` -- and a breadth cell that quietly moved line would be compared against the
# anchor as if it were the same model. Override only when the move is intended and recorded
# (docs/experiments/pilot2-phase2/FINETUNING_BREADTH_SPEC.md).
export TFM_EXPECT_CHECKPOINT="${TFM_EXPECT_CHECKPOINT:-tabpfn-v3-classifier-v3_default.ckpt}"

# ---- 3b. Prove the TabPFN licence BEFORE running any arm ----
# A token being PRESENT is not the same as a token WORKING. With an un-accepted
# licence every arm dies in about a second, with a message that reads like a model
# problem ("requires a one-time license acceptance ... no interactive terminal"),
# so the batch burns GPU minutes to learn nothing. Force the gated weight download
# here, once, where the outcome is unambiguous. On failure, stop -- the arms would
# fail identically.
#
# NOTE: `python3 -c` and not a heredoc. The header still documents piping this
# script to `bash -s`, and a heredoc would swallow the rest of the script from stdin.
if [ "$WEIGHTS_CACHED" = "true" ]; then
    echo "########## PREFLIGHT SKIPPED (weights already cached) ##########"
    echo "    the licence gate cannot fire: TabPFN returns before ensure_license_accepted"
else
echo "--- TabPFN auth preflight (forces the gated weight download) ---"
# On failure this prints the DECISION INPUTS, not just the exception. The generic
# licence error is raised from a fall-through that has three distinct causes --
# token missing, token invalid (401), or the licence check returning False -- and
# the traceback cannot tell them apart. Three runs were spent guessing which.
# Diagnose in one.
python3 -c '
import os, sys, json
tok = os.environ.get("TABPFN_TOKEN") or ""
if not tok:
    sys.exit("no TABPFN_TOKEN in the environment at all")
print("  token present: %d chars, prefix %s..." % (len(tok), tok[:10]))
# The sha is the decisive comparison: compare it with the value on the local Mac.
# If it DIFFERS, the token was mangled on its way into the container (the onstart
# script embeds it via shell quoting) and no amount of server-side reasoning helps.
# If it MATCHES, the API is rejecting a correct token based on where the request
# comes from.
import hashlib as _h
print("  token sha256 :", _h.sha256(tok.encode()).hexdigest()[:12], "(compare with the local Mac)")
print("  token suffix :", "..." + tok[-6:])

# Proxy env vars matter here. The licence check makes an HTTP request that
# 307-redirects; a proxy that drops the Authorization header across the redirect
# yields 401 -> check_license_accepted returns False -> fall through to browser
# login -> the "no interactive terminal" error, with every input looking correct.
# A cloud container is a likely place to find one configured.
import os as _os
_proxies = {k: v for k, v in _os.environ.items() if "proxy" in k.lower()}
print("  proxy env    :", _proxies if _proxies else "(none set)")

try:
    from tabpfn.settings import settings
    api_url = settings.tabpfn.auth_api_url
    gui_url = settings.tabpfn.auth_gui_url
    print("  api_url      :", api_url)
    print("  gui_url      :", gui_url)
except Exception as e:
    print("  could not read tabpfn settings:", e)

try:
    from tabpfn.browser_auth import verify_token, check_license_accepted, _get_license_name
    v = verify_token(tok, api_url)
    print("  verify_token :", v, "(True ok / False invalid-401 / None unreachable)")

    repo = "tabpfn_3"
    try:
        lic = _get_license_name(repo)
        print("  licence name :", lic, "(read from the HF model card for Prior-Labs/%s)" % repo)
    except Exception as e:
        lic = None
        print("  licence name : EXCEPTION:", type(e).__name__, e)

    if lic:
        acc = check_license_accepted(tok, api_url, lic)
        print("  accepted?    :", acc, "(True ok / False not-accepted-or-401 / None unreachable)")
        print("  -> if verify_token is True and accepted? is False, the server is")
        print("     rejecting THIS licence name for THIS token on the box.")

        # Raw status and body, because the boolean collapses 401, 403 and a
        # malformed body into the same answer. Also report the egress IP: if the
        # token sha matches the local value and this still returns 401, the
        # rejection is origin-based and no local configuration will fix it.
        import subprocess as _sp
        import urllib.error as _ue
        import urllib.request as _u
        for _label, _url in (("protected", api_url.rstrip("/") + "/protected/"),
                             ("licence", api_url.rstrip("/") + "/account/license/?version=" + lic)):
            _req = _u.Request(_url, headers={"Authorization": "Bearer " + tok})
            try:
                with _u.urlopen(_req, timeout=15) as _r:
                    print("  raw %-9s: HTTP %s %s" % (_label, _r.status, _r.read()[:110]))
            except _ue.HTTPError as _e:
                print("  raw %-9s: HTTP %s %s" % (_label, _e.code, _e.read()[:160]))
            except Exception as _e:
                print("  raw %-9s: %s %s" % (_label, type(_e).__name__, _e))
        try:
            _ip = _sp.run(["curl", "-s", "--max-time", "10", "https://api.ipify.org"],
                          capture_output=True, text=True).stdout.strip()
            print("  egress IP    :", _ip or "(unknown)")
        except Exception:
            pass

        # One run should diagnose AND, if a proxy is the cause, confirm the cure.
        if v is not True or acc is not True:
            for k in [k for k in os.environ if "proxy" in k.lower()]:
                os.environ.pop(k, None)
            os.environ["NO_PROXY"] = "*"
            os.environ["no_proxy"] = "*"
            print("  --- retry with all *_proxy vars unset, NO_PROXY=* ---")
            print("  verify_token :", verify_token(tok, api_url))
            print("  accepted?    :", check_license_accepted(tok, api_url, lic))
            print("  -> if these flip to True, a PROXY was mangling the request and")
            print("     unsetting the proxy vars is the fix.")
except Exception as e:
    print("  auth introspection failed:", type(e).__name__, e)

import numpy as np
from tabpfn import TabPFNClassifier
rng = np.random.default_rng(0)
X = rng.random((24, 4))
y = (X[:, 0] > 0.5).astype(int)
TabPFNClassifier(n_estimators=1, device="cpu", random_state=0).fit(X, y)
print("  TABPFN_AUTH_OK - weights downloaded and a fit completed")
'
PREFLIGHT_RC=$?
if [ "$PREFLIGHT_RC" -ne 0 ]; then
    BOOTSTRAP_REASON="preflight failed: weights/licence unavailable (rc=$PREFLIGHT_RC)"
    echo "########## PREFLIGHT FAILED (rc=$PREFLIGHT_RC) ##########" >&2
    echo "FATAL: the token/licence cannot download weights; refusing to run arms" >&2
    echo "       that would fail identically. Accept the licence at" >&2
    echo "       https://ux.priorlabs.ai (Licenses tab), then re-run." >&2
    exit 3
fi
echo "########## PREFLIGHT OK ##########"
fi

# ---- 3c. Benchmark mode: one timed fit, and no arms (#528) ----
# This is the paid half of #526: a single fit whose wall time sizes the fair test. It rides the
# same instance, deps, weights and licence checks as a pilot run -- those are exactly what makes
# the timing representative -- and then replaces the arm loop with one command. The mode and its
# frame were validated in section 0b, before any of that paid work.
#
# The record travels through the SAME channel as the arms' evidence: emit_artifacts.sh writes the
# __ARTIFACTS_* markers into the log and verify_artifacts.py unpacks them. No second transport.
if [ -n "$BENCHMARK" ]; then
    BENCH_OUT="outputs/benchmark"
    # The launcher's run stamp is the join key with the cost record. A direct run on a box has
    # no launcher, so it falls back to its own UTC stamp rather than borrowing a stale one.
    BENCH_STAMP="${TFM_RUN_STAMP:-$(date -u +%Y%m%dT%H%M%SZ)}"
    BENCH_RECORD="$BENCH_OUT/regressor-fit-$BENCH_STAMP.json"
    echo
    echo "########## BENCHMARK $BENCHMARK ##########"
    echo "    one fit -> $BENCH_RECORD"
    python3 scripts/benchmarks/benchmark_regressor_fit.py --measure --out "$BENCH_RECORD"
    BENCH_RC=$?
    if [ "$BENCH_RC" -ne 0 ]; then
        BOOTSTRAP_REASON="benchmark rc=$BENCH_RC"
        echo "########## BENCHMARK EXITED rc=$BENCH_RC (no measurement record) ##########" >&2
    fi

    echo
    echo "########## ARTIFACTS ##########"
    ls -l "$BENCH_OUT" 2>/dev/null
    bash scripts/gpu_helpers/emit_artifacts.sh "$BENCH_OUT"
    exit "$BENCH_RC"
fi

# ---- 3c. Fair-test mode: the resolution gate, or the registered run (#555, #564) ----
# gate:    `A_raw` and `B_ft30` on the five folds of the four targets, summary only. The captures
#          are the probe's working files: the container log cannot carry them, and the gate is a
#          pre-spend measurement, not evidence.
# primary: the registered fair test -- the same pair, run again WITH its captures. One process per
#          target, each sealed and emitted as it completes, so a late failure forfeits one target
#          rather than four and each transfer is ~30 MB instead of ~120 MB.
if [ "$FAIRTEST" = "gate" ]; then
    FT_STAMP="${TFM_RUN_STAMP:-$(date -u +%Y%m%dT%H%M%SZ)}"
    FAIR_OUT="outputs/fairtest"
    mkdir -p "$FAIR_OUT"
    echo
    echo "########## FAIRTEST $FAIRTEST ##########"
    python3 scripts/run_fair_test.py --gate --out-root results --run-id "$FT_STAMP"
    FT_RC=$?
    if [ "$FT_RC" -ne 0 ]; then
        BOOTSTRAP_REASON="fairtest gate rc=$FT_RC"
        echo "########## FAIRTEST EXITED rc=$FT_RC (no gate summary) ##########" >&2
    fi
    # The CLI writes results/resolution_gate_<run id>.json; emit a directory holding it.
    cp "results/resolution_gate_${FT_STAMP}.json" "$FAIR_OUT/" 2>/dev/null || true
    echo
    echo "########## ARTIFACTS ##########"
    ls -l "$FAIR_OUT" 2>/dev/null
    bash scripts/gpu_helpers/emit_artifacts.sh "$FAIR_OUT"
    exit "$FT_RC"
fi

if [ "$FAIRTEST" = "primary" ]; then
    FT_STAMP="${TFM_RUN_STAMP:-$(date -u +%Y%m%dT%H%M%SZ)}"
    FAILED_TARGETS=""
    index=0
    for target in ${TFM_FAIRTEST_TARGETS:-frequency_french frequency_spanish severity_french severity_spanish}; do
        echo
        echo "########## FAIRTEST primary $target ##########"
        # One process per target, so the captures of the finished targets are already on the wire
        # when a later one fails. The offset keeps the runner's own id scheme: `_run_ids` would
        # have named them <stamp>+0..3 seconds inside a single process.
        python3 scripts/run_fair_test.py --targets "$target" --arms "${TFM_FAIRTEST_ARMS:-A_raw,B_ft30}" \
            --out-root results --run-id "$FT_STAMP" --run-id-offset "$index" \
            ${TFM_TRAIN_ROWS:+--train-rows "$TFM_TRAIN_ROWS"} \
            ${TFM_FAIRTEST_SEEDS:+--seeds "$TFM_FAIRTEST_SEEDS"}
        rc=$?
        # Named by the same rule the re-emit check uses, so a sealed capture is always recognised.
        run_id="$(python3 scripts/gpu_helpers/fairtest_run_ids.py --stamp "$FT_STAMP" \
            --offset "$index")"
        if [ "$rc" -ne 0 ] || [ ! -f "results/$run_id/capture.json" ]; then
            echo "########## FAIRTEST EXITED rc=$rc ($target wrote no capture) ##########" >&2
            FAILED_TARGETS="$FAILED_TARGETS $target"
        else
            # Emit this target now. The pause lets each chunk outlive several polls of the
            # launcher's ~6.6 MB window; the collector stitches them by sequence number.
            echo "########## EMIT $target ($run_id) ##########"
            PAYLOAD_ID="$run_id" TFM_CHUNK_LINES="${TFM_CHUNK_LINES:-1500}" \
                TFM_CHUNK_PAUSE="${TFM_CHUNK_PAUSE:-20}" \
                TFM_CHUNK_REPEAT="${TFM_CHUNK_REPEAT:-2}" TFM_CHUNK_PASSES="${TFM_CHUNK_PASSES:-2}" \
                bash scripts/gpu_helpers/emit_artifacts.sh "results/$run_id"
        fi
        index=$((index + 1))
    done
    if [ -n "$FAILED_TARGETS" ]; then
        BOOTSTRAP_REASON="fairtest missing:$FAILED_TARGETS"
        echo
        echo "########## FAIRTEST INCOMPLETE: no capture for$FAILED_TARGETS ##########" >&2
        exit 1
    fi
    exit 0
fi

# ---- 4. Run each arm in its own process ----
# Tracked so this script can STATE which arms ran and which died. The exit code cannot:
# the loop is deliberately non-fatal, so rc=0 has always meant "the bootstrap finished",
# never "the arms worked" -- which is how a run whose arms all died recorded as success.
ARMS_OK=""; ARMS_FAILED=""
# No id and no arm list: the four committed arms, as before (#238).
if [ -z "$EXPERIMENT" ] && [ -z "$ARMS" ]; then
    ARMS="A_raw,B_in_domain,E_glm,F_catboost"
fi
if [ -n "$EXPERIMENT" ] && [ -z "$ARMS" ]; then
    # No arm list given: let the declaration name them, in one process. The seeds still come
    # from this launch: dropping them here ran the whole declared range, so a batch that the
    # pre-flight sized at three seeds fitted the poll window and then ran ten (#450).
    echo; echo "########## EXPERIMENT $EXPERIMENT (declared arms) ##########"
    python3 scripts/run_pilot.py --experiment "$EXPERIMENT" ${SEEDS:+--seeds "$SEEDS"}
    rc=$?
    if [ "$rc" -ne 0 ]; then
        echo "########## EXPERIMENT EXITED rc=$rc (137 = OOM SIGKILL) ##########"
        ARMS_FAILED="declared(rc=$rc)"
    else
        ARMS_OK="declared"
    fi
else
for arm in ${ARMS//,/ }; do
    echo
    echo "########## ARM $arm ##########"
    # shellcheck disable=SC2086  # DATASET is a dataset name, not unquoted input
    # The id owns the dataset, sizes and seed; --arms selects within its declaration, so
    # one process per arm still isolates a failure (#238).
    python3 scripts/run_pilot.py ${EXPERIMENT:+--experiment "$EXPERIMENT"} --arms "$arm" \
        ${DATASET:+--dataset "$DATASET"} ${TRAIN_SIZE:+--train-size "$TRAIN_SIZE"} \
        ${TEST_SIZE:+--test-size "$TEST_SIZE"} ${SEEDS:+--seeds "$SEEDS"}
    rc=$?
    if [ "$rc" -ne 0 ]; then
        # 137 => 128+9 SIGKILL, i.e. the OOM killer. Reported, not fatal.
        echo "########## ARM $arm EXITED rc=$rc (137 = OOM SIGKILL) ##########"
        ARMS_FAILED="$ARMS_FAILED ${arm}(rc=$rc)"
    else
        ARMS_OK="$ARMS_OK $arm"
    fi
done
fi

# One line, greppable, stated rather than inferred. bootstrap_rc still cannot carry this: the loop
# is non-fatal by design, so the script exits 0 either way.
echo "########## ARM SUMMARY ok=${ARMS_OK:-none} failed=${ARMS_FAILED:-none} ##########"

# ---- 5a. Which arms actually produced a record? ----
# An arm subprocess can be killed (OOM) leaving NOTHING written, so absence is
# ambiguous: never attempted, or died? The client cannot see this filesystem -- only
# this log -- so state the difference explicitly rather than letting a gap imply it.
# `ls | wc -l` is used rather than `grep -c` because BSD grep exits 1 on an empty file,
# which silently produces a two-line count.
echo
echo "########## ARM RECORDS ##########"
MISSING=""
for a in ${ARMS//,/ }; do
    ok_n="$(ls -1 outputs/finetune/pilot/*/"$a"/meta.json 2>/dev/null | wc -l | tr -d ' ')"
    bad_n="$(ls -1 outputs/finetune/pilot/*/"$a"/meta.FAILED.json \
                   outputs/finetune/pilot/*/"$a"/*/meta.FAILED.json 2>/dev/null | wc -l | tr -d ' ')"
    echo "ARMS_PRESENT $a ok=$ok_n failed=$bad_n"
    if [ "$ok_n" = "0" ]; then MISSING="$MISSING $a"; fi
done
echo "ARMS_MISSING=${MISSING# }"

# ---- 5. Aggregate ----
echo
echo "########## AGGREGATE ##########"
python3 scripts/run_pilot.py --aggregate

echo
echo "########## ARTIFACTS ##########"
ls -lR outputs/finetune/pilot 2>/dev/null | head -40

# ---- 6. Emit results through the LOG STREAM ----
# The only return channel that always works:
#   * `vastai execute` is NOT a shell -- it runs only ls/rm/du, so it can neither
#     run a script nor read a file (a 400 "Invalid command given" otherwise).
#   * SSH needs a registered key, and a TEAM-context account refuses to create one
#   * `vastai copy` wants --identity, i.e. a key again.
# So the container log is it. The payload now includes EVERY ARM'S PREDICTIONS
# (PR-2): R1 returned none, so its headline numbers could be read but never
# recomputed or paired-tested. Predictions are the evidence; metrics are a claim.
#
# Emission lives in its own script so the whole transport can be exercised locally,
# at zero spend, against the verifier that consumes it (verify_artifacts.py):
#
#     bash scripts/gpu_helpers/emit_artifacts.sh <dir> | verify_artifacts.py --raw - --dest <dir>
#
# The payload declares its own size and checksum, so a short read -- a too-small
# --tail window, or a run that died mid-emit -- is reported as such instead of
# surfacing later as a cryptic "truncated gzip input".
echo
echo "########## ARTIFACTS ##########"
bash scripts/gpu_helpers/emit_artifacts.sh outputs/finetune/pilot
exit 0
