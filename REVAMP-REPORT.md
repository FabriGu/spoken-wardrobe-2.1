# REVAMP-REPORT — branch `revamp/2026-12` (not pushed)

## 2026-12-14 /goal run: test suite + the previous "next 3 steps", test-first

Each step: failing test first → implement → `demo/test.sh` green → commit.

| Step | Commit | Test that went red first |
|---|---|---|
| End-to-end test + suite runner `demo/test.sh` | e51ea31 | `test_e2e`: `run.py` had no `--out`/`--max-frames` |
| 1. Per-limb warp: sleeves rotate about the shoulder to follow shoulder→elbow (Python + viewer) | e51207b | `test_sleeves_follow_arms`, `test_elbow_fallback_when_not_visible`, node `raised arms rotate the sleeves` |
| 2. Forearms/hands drawn in front of the garment: capsule ∩ PoseLandmarker segmentation mask (Python + viewer) | 28d39f5 | `test_forearm_in_front_of_garment`, `test_wrists_hidden_collapse_to_elbow`, node `armCapsules`/`maskAlpha` |
| 3. Speed: models cached per process, `run.py --serve` exposes POST `/generate` (speech or text), viewer gets Speak/Type, pose `full` by default | f388ecb | `test_live` (no `make_server`), e2e `pose_model == "full"` |

Viewer math moved into `demo/web/overlay.js` (an ES module, tested with `node --test`, no npm). It uses the same test numbers as `demo/overlay.py`.
Samples: `demo/sample/sleeves_grid.jpg`, `occlusion_grid.jpg`, `browser_occlusion.png`, `browser_live.png`.

### Verified (`demo/test.sh`, exit 0)

```
$ demo/test.sh; echo exit=$?
test_cutout_anchors_composite (test_overlay.Overlay.test_cutout_anchors_composite) ... ok
test_elbow_fallback_when_not_visible (test_overlay.Overlay.test_elbow_fallback_when_not_visible) ... ok
test_forearm_in_front_of_garment (test_overlay.Overlay.test_forearm_in_front_of_garment) ... ok
test_sleeves_follow_arms (test_overlay.Overlay.test_sleeves_follow_arms) ... ok
test_wrists_hidden_collapse_to_elbow (test_overlay.Overlay.test_wrists_hidden_collapse_to_elbow) ... ok
test_speech_to_overlay_video (test_e2e.EndToEnd.test_speech_to_overlay_video) ... ok
  (e2e timings.json) asr_whisper_base 6.31 s, prompt 0.96 s, garment_sd_turbo_total 17.02 s, pose_model full,
  pose_ms_per_frame 12.5, frames 45, frames_with_pose 12, frames_occluded 12, overlay_video 6.44 s, total 30.75 s
test_bad_request (test_live.LiveServer.test_bad_request) ... ok
test_warm_generate_text_then_speech (test_live.LiveServer.test_warm_generate_text_then_speech) ... ok
cold: {'prompt': 1.142, 'sd_turbo_inference_only': 8.54, 'garment_sd_turbo_total': 18.591, 'cutout': 0.011, 'total': 19.764}
warm: {'asr_whisper_base': 2.306, 'prompt': 1.472, 'sd_turbo_inference_only': 8.724, 'garment_sd_turbo_total': 8.726, 'cutout': 0.052, 'total': 12.589}
Ran 8 tests in 65.784s
OK
ℹ tests 6
ℹ pass 6
ℹ fail 0
exit=0
```

- The e2e test runs the one demo command (`run.py`, default `fixtures/speech.wav` → `fixtures/body.mp4`) and asserts that garment.png/json, overlay.mp4, screenshot.jpg and timings.json exist and that every stage is timed.
- Warm speech → garment takes **8–13 s** (cold 18–30 s); the goal was about 15 s. Pose `full` runs at 12.5–17 ms/frame against 27.7 for `heavy`.
- Full video (240 frames, `--text`): pose found in 207 frames and occlusion applied in all 207; total 38 s.
- Browser (Playwright/Chromium via `run.py`'s server): sleeves and forearm occlusion render at about 50–100 fps. Typing "an orange puffer jacket" swapped the garment live, 9.8 s warm and 20.5 s cold. The only console error is a missing favicon.

### Blocked / not done (this run)
- The browser **Speak** button (MediaRecorder → `/generate`) is untested because no mic is available headless. The server side is tested with the wav fixture. Listed under "Needs hardware".
- Still no `review-adversarial` pass through `delegate.sh`, because the worker rules forbid nested agents. I self-reviewed instead and fixed two issues: a single-stroke `lineWidth` bug, and a guard for a mask size that differs from the video size.
- `.env.example` is still not written: a permission rule denies `.env*` files, and the demo needs no keys.

### What you should decide
1. Merge `revamp/2026-12` → `main` (the legacy pipelines are untouched).
2. Keep the 2D overlay (now with arms and occlusion) as the product path, or spend GPU time on a diffusion try-on such as CatVTON or FASHN VTON, or on TRELLIS.2 → GLB (see MODELS-2026.md).
3. Archive `spoken-wardrobe-minimal copy`.

### Next 3 steps
1. Garment shape from the prompt: more silhouettes (trousers or skirt on hip→knee, hats on the head) chosen by `garment_kind`.
2. Sleeve elbow bend: split each sleeve again at the elbow for long sleeves (warp along shoulder→elbow→wrist).
3. Test the browser Speak button on a real mic and webcam, then tune `ARM_WIDTH`/`HAND` on live footage.

---

# Earlier run (2026-12-13/14 overnight)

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

## Next 3 steps (done 2026-12-14, see top)

1. Per-limb warp: split the garment into torso and sleeve pieces, then warp the sleeves along shoulder→elbow→wrist (in both `demo/overlay.py` and the viewer).
2. Use the PoseLandmarker segmentation mask to draw arms that pass in front of the garment.
3. Speed up `run.py`: use the lite/full pose model for rendering and keep sd-turbo loaded in a small server, so `--mic` → garment takes about 15 s.
