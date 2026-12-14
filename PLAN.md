# PLAN — revamp 2026-12: speak a garment, see it on your body in the browser

Goal: one command runs speech → prompt → garment image → body overlay, on a recorded video
(or webcam in the browser), fully local on the M5 Mac, with timings logged.

## Locked decisions

- **Everything local, no NYU ComfyUI / Rodin dependency** for the default path. Old paths stay untouched.
- **ASR:** `openai/whisper-base` via `transformers` pipeline (already installed + cached). Audio decoded by ffmpeg subprocess (no new deps).
- **Prompt:** local Ollama `llama3.2` if the server answers on :11434, else a fixed template. Never a paid API.
- **Garment:** `stabilityai/sd-turbo` txt2img on MPS (cached, 512px, 2 steps), "flat lay garment on white" prompt; background removed by white-threshold + largest connected component (OpenCV).
- **Body:** MediaPipe Pose Landmarker (heavy `.task` in `models/`, from the copy's `src/pose/`). Python for the saved video; `@mediapipe/tasks-vision` from CDN in the browser.
- **Overlay:** 2D affine warp of the garment from 3 anchors (both shoulders + mid-hip), EMA-smoothed. No 3D cloth sim in this revamp (see MODELS-2026.md for the upgrade path: TRELLIS.2 / Hunyuan3D 2.1 / diffusion try-on).
- **One command:** `python demo/run.py` (defaults to `fixtures/body.mp4` + `fixtures/speech.wav`), writes `output/demo/<ts>/` (garment.png, overlay.mp4, screenshot.jpg, timings.json) and `--serve` opens the browser viewer.
- Old `src/modules/*` pipelines are legacy; do not refactor them.

## Steps

1. Diff `spoken-wardrobe-minimal copy` (feature/simplified-2d-gallery) → merge what's missing.
2. MODELS-2026.md: SOTA survey + what runs on this Mac vs GPU, with latency.
3. Fixtures: `fixtures/body.mp4` (recorded body), `fixtures/speech.wav` (macOS `say`).
4. `demo/run.py`: ASR → prompt → sd-turbo → cutout → pose overlay → mp4 + screenshot + timings.
5. Self-check `demo/test_overlay.py` (warp/cutout math, no models).
6. Browser viewer `demo/web/index.html`: webcam or video + garment overlay via MediaPipe JS.
7. CLAUDE.md to the hygiene bar, REVAMP-REPORT.md.

## Phase 2 (2026-12-14, /goal): suite + REVAMP-REPORT "next 3 steps", test-first

Locked: stdlib `unittest` + `node --test` (no pytest/npm deps), suite = `demo/test.sh`. Viewer math in `demo/web/overlay.js`
mirrors `demo/overlay.py` with the same test numbers.

8. End-to-end test (`demo/test_e2e.py`): speech fixture → garment → overlay on `fixtures/body.mp4` (45 frames), asserts outputs + timings.
9. Per-limb warp: sleeves rotate about the shoulder to follow shoulder→elbow (Python + viewer).
10. Occlusion: forearm/hand capsule ∩ PoseLandmarker segmentation mask redrawn over the garment (Python + viewer).
11. Speed: models cached per process; `run.py --serve` exposes POST `/generate` (speech or text) for the viewer; pose model `full` by default.
