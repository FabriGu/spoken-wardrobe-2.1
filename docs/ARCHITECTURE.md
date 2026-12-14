# Spoken Wardrobe (minimal) — Architecture

Deep reference moved out of CLAUDE.md / AGENTS.md during the 2026-10 config audit. Describes the
original Rodin-API pipeline (`src/modules/speech_to_clothing_with_rodin_api.py`). Later work
(Gaussian splats, `lookbook/`, `timeline/`) is documented in `gaussian_test/*.md`, `lookbook/*.md`
and `docs/250326_gaussian_vs_polygon_analysis.md`.

## Pipeline flow (`SpeechToClothingPipeline`)

Stages run sequentially; each depends on the previous one completing.

1. Microphone calibration (3s) — measures ambient noise to set volume threshold
2. Camera init — OAK-D Pro + BlazePose
3. Body detection — waits for a BlazePose detection
4. Speech detection — volume spike above threshold
5. Recording (10s fixed)
6. Transcription — Whisper base
7. A-pose capture — 3s countdown
8. BodyPix segmentation — torso, arms, upper legs
9. 2D generation (30–60s) — remote ComfyUI, SDXL inpainting
10. 3D generation (60–90s) — Rodin API, image → GLB
11. Save outputs to a timestamped folder

`speech_to_clothing_with_gaussian.py` is the alternative that replaces step 10 with a local
Gaussian splat (~1s, no API key), output PLY.

## Modules

| File | Responsibility |
|------|----------------|
| `src/modules/speechRecognition.py` | `SpeechRecognizer`: PyAudio + Whisper; MPS/CUDA/CPU detection; fixed 10s, 16 kHz mono |
| `src/modules/comfyui_client.py` | `ComfyUIClient`: multipart upload, workflow JSON with variable substitution, queue + poll, download |
| `src/modules/speech_to_clothing_with_rodin_api.py` | Orchestrator; `BodyPartSelector`; direct HTTP Rodin calls; state machine; optional WebSocket UI; metadata saving |
| `src/modules/prompt_enhancer.py` | Turns short descriptions into prompts; optional OpenAI (`gpt-3.5-turbo`), rule-based fallback; blocks sexualized terms |
| `src/modules/speech_to_2d_generation.py` | 2D-only pipeline variant (Dec 2025 playtest) |
| `src/ui/websocket_server.py` | `PipelineWebSocketServer`: async server in daemon thread; broadcasts state, camera frames (30 FPS), audio levels, mesh; thread-safe queue sync→async |
| `src/ui/state_manager.py` | `StateManager`: states IDLE, LISTENING, RECORDING, TRANSCRIBING, A_POSE, CAPTURING, GENERATING_2D, GENERATING_3D, PREVIEW, CALIBRATING, TRY_ON, ERROR; keeps transition history |
| `src/ui/mesh_calibrator.py` | `MeshCalibrator`: position/scale/rotation from shoulders (11, 12) + hips (23, 24); `validate_a_pose()`, `calibrate_offset()`; exponential smoothing |
| `src/ui/camera_broadcaster.py` | `CameraBroadcaster`: background camera thread, non-blocking frames, skeleton overlay, fatal-error signaling |
| `src/ui/bone_rotation_calculator.py` | Skeletal animation calculations |
| `src/utils/firebase_storage.py` | Optional gallery storage (`firebase-credentials.json`, gitignored) |
| `src/pose/mediapipe_pose.py` | MediaPipe pose utilities |

Frontend (`static/`): `index.html` (all state screens as divs + Three.js canvas), `css/style.css`
(dark theme, purple/pink gradients, countdown/waveform/progress-ring animations), `js/app.js`
(entry), `js/websocket.js` (reconnect + heartbeat), `js/state_manager.js` (screen switching),
`js/three_scene.js` (GLB from base64, lerped transforms), plus skinning/diagnostic modules
(`SkinWeightTransfer.js`, `MediaPipePoseDriver.js`, `MeshAligner.js`, ...). Three.js 0.160.0 via CDN.

## Key configuration points (line numbers as of commit 382d25f)

In `src/modules/speech_to_clothing_with_rodin_api.py`:

- Mic device (~l.302): `self.find_microphone_by_name("MacBook Pro Microphone")` — `None` = system default
- Volume threshold (~l.336): `self.ambient_noise_level * 2.5` — lower = more sensitive
- SD settings (~l.679–681): `seed = 100`, `steps = 35` (20–50), `cfg = 9.5` (7–12)
- Rodin (~l.824–830): `tier 'Regular'`, `quality_override '5000'` (5000–10000), `material 'PBR'`, `mesh_mode 'Raw'`, `mesh_simplify 'true'`
- ComfyUI URL (`__init__` default and `__main__`): `http://itp-ml.itp.tsoa.nyu.edu:9199`
- `BodyPartSelector.DRESS_PARTS` (~l.78): torso front/back, upper+lower arms front/back, upper legs front/back. Excludes lower legs, feet, hands, face.

## External services

- ComfyUI: `http://itp-ml.itp.tsoa.nyu.edu:9199` (NYU network/VPN). Workflow `workflows/sdxl_inpainting_api.json`; checkpoint `512-inpainting-ema.safetensors` must exist on the server.
- Rodin: `https://api.hyper3d.com/api/v2/rodin`, key from https://hyperhuman.deemos.com/ in `RODIN_API_KEY`; "Regular" tier, rate-limited daily.
- BlazePose: `external/depthai_blazepose` (clone of geaxgx/depthai_blazepose) provides `BlazeposeDepthai(Edge)` and `BlazeposeRenderer`.

## Pinned stack (from requirements-*.txt)

Python 3.11.x; numpy 1.24.3; torch 2.1.0 (MPS on Mac); tensorflow-macos 2.15.0 + tensorflow-metal 1.1.0
(Mac) / tensorflow 2.15.0 (PC); tf-bodypix 0.1.0; mediapipe 0.10.8; depthai 2.24.0.0;
transformers 4.35.2; opencv-python-headless 4.8.1.78; pillow 10.1.0; pyaudio 0.2.14; requests 2.31.0;
websockets>=12.0; aiohttp>=3.9.0. PC: CUDA 11.8+ with matching cuDNN, PyTorch from pytorch.org.

## Output structure

`comfyui_generated_mesh/<unix_timestamp>/`: `original_frame.png`, `mask.png`,
`generated_clothing.png`, `clothing_mesh.glb`, `metadata.json` (prompt, seed, steps, cfg, timestamps).

## Removed from the minimal version

Cage deformation (chumpy, scipy), trimesh/pyglet/networkx utilities, TripoSR (superseded by Rodin),
gpytoolbox LBS, local diffusers. Re-added: WebSocket Three.js UI (`--ui`), BlazePose mesh calibration.
