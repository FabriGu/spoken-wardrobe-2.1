# MODELS-2026 — what to use for "speak a garment, see it on your body" (Dec 2026)

Machine: **Apple M5, 24 GB unified memory, macOS 26**, MPS. "Measured" = timed in this repo
(`demo/sample/timings_*.json`) with another heavy Ollama job sharing the GPU, so treat them as upper
bounds. Everything else comes from the cited sources and is **not verified here**.

## Stage-by-stage

| Stage | Pick now (runs on this Mac) | Latency here | Better, needs a GPU / cloud | Notes |
|---|---|---|---|---|
| Speech → text | `openai/whisper-base` via `transformers` (cached) | **measured 6–24 s** incl. model load, ≈1 s warm | whisper-large-v3 / faster-whisper-large-v3 (cached locally, CPU-slow) | Fixed 10 s mic clip (project rule). |
| Text → garment prompt | Ollama `llama3.2` (local, already pulled) | **measured 2–3 s** warm; fallback template when Ollama busy | any hosted LLM | Optional; the template fallback is fine. |
| Text → garment image | `stabilityai/sd-turbo`, 1-step texture + 4-step img2img into a drawn silhouette | **measured 10–21 s** inference (one 119 s outlier under contention), 26–35 s with load | SDXL-Turbo / FLUX.1-schnell / FLUX-Kontext (8–24 GB VRAM); remote ComfyUI (NYU) for SDXL inpainting | sd-turbo always fills the frame with fabric, so the silhouette trick is what makes it usable. |
| Body tracking (Python, for saved video) | MediaPipe Pose Landmarker **heavy** (`models/pose_landmarker.task`) | **measured 74–151 ms/frame** CPU | — | Fine for offline rendering. |
| Body tracking (browser) | `@mediapipe/tasks-vision` 0.10.14 PoseLandmarker **lite**, GPU delegate | **measured ≈50 fps** in Chromium (Playwright) | — | Optional segmentation mask for occlusion. Docs say detect() blocks the main thread, so move it to a worker if needed. |
| Image → 3D garment mesh | TRELLIS.2 community Mac port (`trellis-mac`, Metal) or Hunyuan3D 2.1 Mac/MLX port | cited: ~10× slower than CUDA; needs ≥24 GB and ~12–15 GB of weights | TRELLIS.2 / Hunyuan3D 2.1 on CUDA (minutes → tens of seconds); Rodin API (paid, existing code) | Only 39 GB disk free, so not installed this run. Hunyuan license has a >1M MAU clause. |
| Realistic try-on (garment onto the person's photo) | none practical on MPS | — | Diffusion VTON: FASHN VTON 1.5 (open weights), CatVTON / IDM-VTON, newer TAMF-VTON, PROMO, OmniVTON++ (training-free). LiveMirror reports real-time diffusion try-on on a **16 GB consumer GPU** | Hundreds of ms to seconds per frame on a GPU; the honest upgrade path for "looks like you're wearing it". |
| Text → sewing pattern / simulatable 3D garment | — | — | GarmageNet (code released), GarmentDiffusion, DressCode, AIpparel | Research code, CUDA. Pairs with cloth sim for true 3D drape. |

## Recommendation

1. **Today (shipped in `demo/`)**: whisper-base → llama3.2 → sd-turbo silhouette img2img → MediaPipe 2D
   affine overlay. Fully local and free. Measured 123–232 s end to end on the shared M5, with most of it in rendering
   the 240-frame video (heavy pose model on CPU) and sd-turbo. Speech to garment PNG alone takes about 45 s.
2. **Next quality jump without a GPU**: per-limb warping (sleeves follow the arms) plus the MediaPipe segmentation mask for
   arm-over-garment occlusion. Pure JS, no new models.
3. **With a GPU (NYU ITP server or a borrowed 16–24 GB card)**: run a diffusion VTON (FASHN VTON 1.5 /
   CatVTON) on a keyframe, then track it with the 2D overlay; or TRELLIS.2 for a GLB to feed the existing
   Three.js skinning path.

## Sources

- [LiveMirror: real-time diffusion VTON on a consumer GPU](https://arxiv.org/pdf/2611.30461)
- [OpenVTON-Bench](https://arxiv.org/html/2601.22725v1), [OmniVTON++](https://arxiv.org/html/2602.14552v1), [PROMO](https://arxiv.org/html/2603.11675), [TAMF-VTON](https://arxiv.org/pdf/2607.14807), [OpenTryOn](https://github.com/tryonlabs/opentryon)
- [TRELLIS.2 on Apple Silicon (korben.info)](https://korben.info/en/trellis-mac-microsoft-image-to-3d-apple-silicon.html), [M1 Max hands-on](https://lilting.ch/en/articles/trellis2-m1-max-hands-on), [trellis2mlx](https://github.com/lyonsno/trellis2mlx)
- [Hunyuan3D 2.1 Mac port](https://raw.githubusercontent.com/VladimirTalyzin/hunyuan3d-2.1-mac/main/README.md), [hy3dmlx shape v2.1](https://huggingface.co/AgenticVibes/hy3dmlx-shape-v2.1)
- [GarmageNet](https://arxiv.org/html/2504.01483v4), [GarmentDiffusion](https://arxiv.org/html/2504.21476v4), [DressCode](https://arxiv.org/html/2401.16465v4), [AIpparel](https://arxiv.org/pdf/2412.03937)
- [MediaPipe Pose Landmarker for Web](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker/web_js)
