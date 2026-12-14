# CLAUDE.md

Spoken Wardrobe (DreamWear): speak a dress description → OAK-D/BlazePose body capture → BodyPix mask →
remote ComfyUI SDXL inpainting → 3D (Rodin API GLB, or local Gaussian splat) shown on the body in a
Three.js browser UI.

**Status:** paused (last commit 2026-03-25 on branch `gaussian-exploration`; uncommitted lookbook edits
in the tree). Other branches: `main`, `lookbook-era`, `3d-trying-fix`, `feature/simplified-2d-gallery`.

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
python verify_setup.py                                           # imports/deps, no hardware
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

- **numpy 1.24.3** — do not upgrade to 2.x; breaks TensorFlow/BodyPix.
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

If `src/modules/speech_to_clothing_with_rodin_api.py` or `verify_setup.py` no longer exists, this file is stale — re-audit before trusting it.
