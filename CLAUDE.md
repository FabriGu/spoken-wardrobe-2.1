# CLAUDE.md

Spoken Wardrobe (DreamWear): speak a garment description, then see it overlaid on your body in the browser. Default path is local
(`demo/`: whisper → sd-turbo → MediaPipe overlay). Legacy path: OAK-D + BodyPix + NYU ComfyUI + Rodin/Gaussian 3D in Three.js.

**Status:** active (revamp 2026-12 on branch `revamp/2026-12`, unpushed). The new default path is the
fully local `demo/` (no OAK-D, ComfyUI or Rodin); the `src/modules/*` pipelines are legacy. Plan/progress:
`PLAN.md`, `PROGRESS.md`; model survey: `MODELS-2026.md`; last run: `REVAMP-REPORT.md`.

## Demo — speak a garment, see it on the body (local, M-series Mac, venv active)

```bash
cd spoken-wardrobe-minimal
venv/bin/python demo/run.py                      # fixtures/speech.wav + fixtures/body.mp4 -> output/demo/<ts>/
venv/bin/python demo/run.py --serve              # + live viewer at http://127.0.0.1:8090: Speak/Type -> new garment (~10 s, models warm)
venv/bin/python demo/run.py --text "a green velvet coat" --video my.mp4 --pose lite
demo/test.sh                                     # VERIFY: unit + e2e (real models, ~1-2 min) + live server + node viewer tests
FAST=1 demo/test.sh                              # overlay math + node only (<1 s)
```

Outputs per run: `garment.png` (RGBA) + `garment.json` (anchors), `overlay.mp4`, `screenshot.jpg`, `timings.json`.
Viewer: `demo/web/?garment=/output/demo/<ts>/garment.png&video=/fixtures/body.mp4` (or `video=webcam`),
served from the repo root. It loads MediaPipe JS + model from CDN, so it needs internet. Speak/Type only work when
served by `run.py --serve` (POST `/generate` → `output/live/<ts>/`). Viewer math lives in `demo/web/overlay.js`.

- Models: `openai/whisper-base` + `stabilityai/sd-turbo` (HF cache), Ollama `llama3.2` (optional; falls back
  to a template after 15 s), MediaPipe `models/pose_landmarker_{lite,full,heavy}.task` (gitignored, auto-downloaded; default full: 17 vs 28 ms/frame heavy).
- AVOID plain sd-turbo txt2img for garments: it always fills the frame with fabric, so cutout fails. The demo
  draws a silhouette (`demo/overlay.py` `SILHOUETTE`), fills it with a 1-step texture, and runs img2img at strength 0.6.
- Calibration knobs: `ANCHORS`, `SLEEVES`, `REST_ELBOW`, `ARM_WIDTH`, `HAND`, `PERSON`, `SMOOTH`, `MIN_VIS` in
  `demo/overlay.py` — mirror any change in `demo/web/overlay.js` (both have tests on the same numbers).
- Garment = torso piece (3-point affine) + sleeve pieces rotated about the shoulder to follow shoulder→elbow; forearms/hands
  are redrawn on top from the video where the arm capsule AND the PoseLandmarker segmentation mask agree.
- AVOID occluding with the whole segmentation mask: the torso is "person" too, so the garment vanishes. Capsule ∩ mask only.
- `python -m http.server` can't seek video (no Range requests): in browser tests wait for `currentTime`, don't set it.
- Do not change the self-check anchors without checking that they stay inside `SILHOUETTE` (the test asserts this).

## Legacy pipelines (OAK-D + NYU ComfyUI + Rodin)

Deep reference (modules, states, config line numbers, pinned stack, outputs): `docs/ARCHITECTURE.md`.
Gaussian work: `gaussian_test/CONTEXT_RESUME.md`, `gaussian_test/DEVELOPMENT_PLAN.md`,
`docs/250326_gaussian_vs_polygon_analysis.md`. Lookbook: `lookbook/QUICKSTART.md`.

## Setup (Python 3.11.x only — not 3.12+)

```bash
cd spoken-wardrobe-minimal
./setup_mac.sh                     # automated Mac setup, or manually:
python3.11 -m venv venv && source venv/bin/activate
pip install --upgrade pip setuptools wheel
pip install -r requirements-core.txt -r requirements-mac.txt   # or requirements-pc.txt
sed -i '' 's/np\.bool$/np.bool_/g' venv/lib/python3.11/site-packages/tfjs_graph_converter/util.py
cd external && git clone https://github.com/geaxgx/depthai_blazepose.git && cd ..
```

Mac also needs `brew install portaudio`. PC: CUDA 11.8+ / cuDNN, plain `tensorflow`, PyAudio may need an unofficial wheel.

## Run (from `spoken-wardrobe-minimal/`, venv active)

```bash
export RODIN_API_KEY=...                                        # only for Rodin 3D
python src/modules/speech_to_clothing_with_rodin_api.py --ui     # browser UI at http://localhost:8080
#   flags: --viewer (OpenCV debug windows), --skip-3d (no Rodin credits), --api-key
python src/modules/speech_to_clothing_with_gaussian.py           # local Gaussian splat variant
python test_ui_server.py                                         # UI only, no camera; cycles states
cd lookbook && python3 server.py --port 8081                     # lookbook compositions
```

## Verify

```bash
python verify_setup.py      # imports/deps; currently SEGFAULTS (exit 139) at the depthai BlazePose import, see REVAMP-REPORT.md
python src/modules/speech_to_clothing_with_rodin_api.py --skip-3d   # end-to-end minus Rodin (needs mic + OAK-D + ComfyUI)
```

Component self-tests: `python src/modules/speechRecognition.py`, `comfyui_client.py`, `prompt_enhancer.py`.

## Hardware & services

- OAK-D Pro on USB 3.0 (BlazePose depth tracking). Not detected → try another port; check `lsusb | grep Movidius` (Linux) or System Report (Mac).
- Mic selected by name `"MacBook Pro Microphone"` in the Rodin pipeline; threshold = ambient × 2.5 after 3s calibration.
- ComfyUI `http://itp-ml.itp.tsoa.nyu.edu:9199` (NYU network / VPN). Check: `curl http://itp-ml.itp.tsoa.nyu.edu:9199/system_stats`. Workflow `workflows/sdxl_inpainting_api.json`, checkpoint `512-inpainting-ema.safetensors` on server.
- Rodin API `https://api.hyper3d.com/api/v2/rodin`, key in `RODIN_API_KEY`; rate-limited daily.
- Optional: `OPENAI_API_KEY` for `prompt_enhancer.py` (model `gpt-3.5-turbo` hardcoded there), Firebase via gitignored `firebase-credentials.json`.

## Hard constraints / guard rails

- **numpy 1.x** — `requirements-core.txt` pins 1.24.3, but the venv has 1.26.4 and BodyPix imports fine. Do not upgrade to 2.x; it breaks TensorFlow/BodyPix.
- tfjs-graph-converter needs the `np.bool` → `np.bool_` patch above (util.py ~line 30) or BodyPix import fails.
- BodyPix needs RGB — convert BGR frames before inference.
- Keep pipeline stages sequential; do not parallelize.
- Keep the fixed 10s recording — Whisper works best with consistent lengths.
- Changing `sdxl_inpainting_api.json` requires matching checkpoint/nodes on the ComfyUI server.
- Use `--skip-3d` during development to save Rodin credits.
- SD defaults: seed 100, steps 35, cfg 9.5. Rodin: Regular tier, 5000 faces, PBR, Raw mesh.

## Gotchas

- "Cannot import BlazeposeDepthaiEdge" → `external/depthai_blazepose` not cloned.
- Many `*_FIX*.md` / `*_DEBUG*.md` files at repo root are session logs from the mesh-skinning debugging (stretched triangles, weight transfer, MediaPipe deformation); read them before re-debugging those areas.

## Staleness canary

If `demo/run.py`, `src/modules/speech_to_clothing_with_rodin_api.py` or `verify_setup.py` no longer exists, this file is stale — re-audit before trusting it.
