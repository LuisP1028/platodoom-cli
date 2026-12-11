# Verification Blueprint (Auto-Bridged for Run `20261208T004811-059-ljfh`)

## Implementer Manifest: `architecture-implementer.txt`
bin/platodoom.mjs
platodoom/cli.py
platodoom/rsi/__init__.py
platodoom/rsi/agy_runner.py
platodoom/rsi/cli.py
platodoom/rsi/git_gh.py
platodoom/rsi/guardrails.py
platodoom/rsi/improve.py
platodoom/rsi/omp_runner.py
platodoom/rsi/preflight.py
platodoom/rsi/score.py
tests/test_rsi_pipeline_and_cli.py


## Implementer Manifest: `storage-implementer.txt`
platodoom/rsi/config.py
platodoom/rsi/fs_utils.py
platodoom/rsi/state.py
platodoom/rsi/qwen_coalesce.py
platodoom/rsi/diff_gen.py
platodoom/rsi/extract.py
platodoom/rsi/report.py
tests/test_rsi_extract_state_report.py


## Implementer Manifest: `optimization-implementer.txt`
platodoom/tools.py
platodoom/session.py
platodoom/catalog.py
platodoom/config.py
platodoom/onboarding.py
scripts/omp_qwen_adapter.py
tests/test_rsi_omp_and_caps_cleanup.py

