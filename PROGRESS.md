# PROGRESS — revamp 2026-12 (see PLAN.md)

- [x] 1. Diffed `spoken-wardrobe-minimal copy`: pose/2D-pipeline/ComfyUI changes were already here; merged its SkinWeightTransfer skeleton fixes (550c402)
- [x] 2. MODELS-2026.md
- [x] 3. Fixtures: `fixtures/body.mp4`, `fixtures/speech.wav`
- [x] 4. `demo/run.py` end-to-end → `output/demo/<ts>/` + timings.json
- [x] 5. `demo/test_overlay.py` self-check
- [x] 6. Browser viewer `demo/web/index.html` (verified in Chromium via Playwright, ~50 fps)
- [x] 7. CLAUDE.md + REVAMP-REPORT.md

## Needs hardware

- [ ] `demo/run.py --mic`: live 10 s mic recording (only file input tested)
- [ ] Viewer with `&video=webcam` (only the recorded video tested; needs camera permission)
- [ ] Legacy OAK-D pipeline: `verify_setup.py` segfaults (exit 139) when importing depthai BlazePose. Untested with the device attached
