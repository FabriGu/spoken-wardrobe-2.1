# REVAMP-REPORT — 2026-12-13/14 overnight run (branch `revamp/2026-12`, not pushed)

## Done

- **Resumed the killed run.** `wip/pre-revamp-2026-12-13` and `revamp/2026-12` already existed. The only leftover was `fixtures/body.mp4`, which is now committed. No second wip branch was created.
- **Diffed the copy** (`spoken-wardrobe-minimal copy`, branch feature/simplified-2d-gallery plus its uncommitted edits; read-only). Its MediaPipe `src/pose/`, `speech_to_2d_generation.py`, ComfyUI `model=` param and UI changes were **already identical here**. I merged its two real fixes in `static/js/SkinWeightTransfer.js`: share the body skeleton instead of cloning it, and don't reparent `bones[0]`. I kept this repo's correct direct-array skin-index reads. Not brought over: `prerigged/lowpoly_rigged_full_v1.glb` (only needed by the legacy 3D path) and the copy's debug red sphere.
- **MODELS-2026.md**: a per-stage table (Mac vs GPU, latency) with sources.
- **PLAN.md / PROGRESS.md** with locked decisions.
- **New local pipeline `demo/`** (no ComfyUI, Rodin or OAK-D; no new pip dependencies):
  whisper-base ASR → Ollama llama3.2 (template fallback) → sd-turbo **silhouette img2img** → MediaPipe pose → 3-point affine overlay → H.264 mp4 + screenshot + `timings.json`.
- **Browser viewer** `demo/web/index.html`: MediaPipe JS on the recorded video or the webcam, the garment overlaid, and a screenshot button.
- **CLAUDE.md** updated to the hygiene bar: status, demo run/verify, the new AVOID gotcha, stale numpy and verify facts corrected.

## Verified

```
$ venv/bin/python demo/run.py            # one command, defaults to fixtures/speech.wav + fixtures/body.mp4
  [asr_whisper_base] 6.38s
Transcript: 'I want a red silk jacket with gold embroidery.'
  [prompt] 3.10s
Garment (ollama:llama3.2): A vibrant, hand-embroidered red silk jacket features intricate golden threads and patterns.
  [garment_sd_turbo_total] 34.45s
  [overlay_video] 84.06s
Saved: output/demo/20261214_002154        (overlay.mp4, screenshot.jpg, timings.json, total 128 s)

$ venv/bin/python demo/run.py --text 'a long blue velvet evening dress'   -> dress silhouette, total 232 s
$ venv/bin/python demo/test_overlay.py   -> overlay self-check OK
Browser viewer (Playwright/Chromium, recorded video): garment tracks the body at 48–53 fps -> demo/sample/browser_viewer.png
```

Samples are committed in `demo/sample/`: `both.jpg` (jacket + dress screenshots), `browser_viewer.png`, `garment_dress.png`, `timings_*.json`. Pose was detected in 207 of 240 frames; the misses are the video's opening title card.

**Timing caveat:** another overnight job (`~/Downloads/drape-overnight`, Ollama/qwen) was sharing the GPU the whole time. sd-turbo inference ranged from 10 s to 119 s and pose from 74 to 151 ms/frame. On an idle machine expect the low end.

## Blocked / not done

- `.env.example` could not be written (a permission rule denies `.env*` files). The demo needs no keys; legacy keys are documented in CLAUDE.md.
- **Legacy `verify_setup.py` segfaults (exit 139)** at the depthai BlazePose import, after torch/TF/BodyPix pass. I did not fix it, since the legacy OAK-D path is outside this revamp.
- No `review-adversarial` pass through `delegate.sh`: this worker's rules forbid nested hidden agents. I did a self-review instead and fixed three edge cases: Ollama error JSON, an empty LLM response, and `--serve` with a video outside the repo.
- Untested (Needs hardware, listed in PROGRESS.md): `--mic` live recording, `video=webcam` in the viewer, and the OAK-D pipeline.
- `--serve` was not run end to end; it opens a browser. The viewer page itself was verified on its own server.

## What you should decide

1. **Merge `revamp/2026-12` into `main`?** The legacy pipelines are untouched, so this is low risk.
2. **2D overlay vs 3D:** keep improving the 2D overlay (sleeves follow the arms, occlusion via the segmentation mask), or put GPU time into a diffusion try-on (FASHN VTON 1.5 / CatVTON) or TRELLIS.2 → GLB for the existing Three.js skinning path. Only 39 GB of disk is free; TRELLIS.2 needs about 15 GB.
3. **Archive the copy folder** (`spoken-wardrobe-minimal copy`)? Everything useful from it is now here; it only holds a .glb and debug code.

## Next 3 steps

1. Per-limb warp: split the garment into torso and sleeve pieces, then warp the sleeves along shoulder→elbow→wrist (in both `demo/overlay.py` and the viewer).
2. Use the PoseLandmarker segmentation mask to draw arms that pass in front of the garment.
3. Speed up `run.py`: use the lite/full pose model for rendering and keep sd-turbo loaded in a small server, so `--mic` → garment takes about 15 s.
