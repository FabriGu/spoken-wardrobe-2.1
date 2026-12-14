# Creativity Layer + Field Sessions — Appendix

Research-only appendix (2026-10-26). No code changed. Context: `docs/ARCHITECTURE.md`,
`gaussian_test/CONTEXT_RESUME.md`. Decisions here are proposals until locked in a `PLAN.md`.

## Thesis

The pipeline (voice → inpaint → 3D → body overlay) is now a commodity. What is ours: the **ritual**
(calibrate → speak 10s → A-pose → reveal) and the **authored output** (lookbook / timeline).
Reboot the creativity layer from "speech is a prompt" to "speech is the material": the words *and*
how they were said (pace, pitch, pauses, loudness) shape the garment.

## Keep / Drop

### Keep

| What | Where | Why |
|---|---|---|
| Ritual state machine + WebSocket UI | `src/ui/state_manager.py`, `src/ui/websocket_server.py`, `static/` | Playtested dramaturgy; swap what fills each state, not the states |
| Mic calibration + fixed 10s recording | `src/modules/speechRecognition.py` | Robust in noisy venues; fixed length is a CLAUDE.md guard rail |
| ComfyUI client pattern | `src/modules/comfyui_client.py` | Reuse for TRELLIS 2 (native in ComfyUI) |
| Timestamped outputs + `metadata.json` | `comfyui_generated_mesh/<ts>/` | Transcript = the field-research dataset |
| Lookbook / timeline | `lookbook/`, `timeline/` | Authored keepsake output; the differentiator |
| OAK-D / BlazePose | `external/depthai_blazepose` | Presence + pose sensing for the ritual only |

### Drop (do not rebuild)

| What | Replace with | Why |
|---|---|---|
| BodyPix mask + SDXL inpaint for the live view | Live VTON API (Decart Lucy 2.1) | 30fps vs 30–60s; better fidelity |
| Polygon overlay skinning (`SkinWeightTransfer.js`, `MediaPipePoseDriver.js`, …) | Live VTON in-session; static 3D in lookbook | See root `*_FIX*.md` logs — high debt, low payoff |
| Rodin as default 3D | TRELLIS 2 via ComfyUI, Rodin as A/B | Open (MIT), handles open surfaces like cloth |
| Hand-rolled splat deformation | Wait for Forwardrobe-class code + Spark 2.0 LBS | Being solved upstream |

### New (minimum)

1. **Garment spec JSON** (ChatGarment-style): silhouette, length, sleeve, fabric, colour, motif,
   plus voice-derived fields. Feeds the live mirror image, the keepsake 3D, optionally a sewing pattern.
2. **Prosody → fabric mapping** from Whisper word timestamps + pitch/energy: pace → drape/flow,
   pitch range → colour variance, pauses → negative space, loudness → structure. Ships with one
   assert-based self-check.
3. **Two speeds:** mirror (seconds, live VTON) during the session; keepsake (minutes, TRELLIS 2 / Rodin
   → lookbook, transcript printed as the garment's label) after.

## Field session protocol

Per session: 5–8 adults, ~20 min each. Run once in a quiet corner and once in a public spot.

1. **Consent.** Written consent for audio, video, body capture. State retention period and
   delete-on-request. No face storage by default. Adults only. Keep the sexualised-term filter on.
2. **Speak.** Mic calibration, then a 10s garment description. Save verbatim transcript with timestamps.
3. **Condition** (within-subjects, rotate order; Wizard-of-Oz where code is missing):
   - **A — current ritual:** speak → A-pose → 60–90s wait → reveal.
   - **B — live mirror:** speak → garment on body in seconds.
   - **C — mirror + refine:** B plus 1–2 "say more" voice edits while wearing it.
   - **D — prosody visible vs hidden:** show (or not) how the way they spoke shaped the garment.
4. **Observe.** Log vocabulary type (literal "red dress" vs evocative "like a storm"), refinement turns,
   time to first smile/laugh, moment of impatience or abandonment.
5. **Exit.** "Is it yours?" (1–5) · "What would you change?" · "Want it sent to you?"

**Synthesis → decisions:**
- B ≥ A on "Is it yours?" → drop the in-session 3D wait.
- C > B → keep the refine loop.
- D shows no effect → drop prosody mapping.

## Small credit jobs

| # | Job | Service | Est. cost | Effort |
|---|---|---|---|---|
| 1 | Live mirror, 30–60s per participant | Decart Lucy 2.1 VTON (~$0.02/s @720p) | $0.60–1.20/person, ~$10/session of 8 | 1–2 days; spike on free signup credits |
| 2 | Keepsake 3D, top 2–3 per session | TRELLIS 2 on NYU ComfyUI | $0 if server GPU fits the 4B model | ½ day to wire |
| 2b | Same garments, A/B | Rodin (existing `RODIN_API_KEY`) | Existing credits, daily rate limit | none |
| 3 | Transcript → spec JSON | Small LLM call (replaces hardcoded `gpt-3.5-turbo`) | < $0.10/session | ½ day |
| 4 | Parked: layered splat garment | Forwardrobe once code is public | ~$5–20 rented GPU | later |

Not worth credits: more Rodin runs for polygon debugging; SDXL inpaint tuning.

## Sources

- Decart Lucy 2.1: https://fal.ai/lucy-2.1 · pricing https://docs.platform.decart.ai/getting-started/pricing.md
- ChatGarment: https://arxiv.org/html/2412.17811v2 · EasyFashion: https://arxiv.org/pdf/2609.18483
- TRELLIS 2 in ComfyUI: https://blog.comfy.org/p/trellis2-and-pixal3d-are-now-native
- Forwardrobe: https://www.alphaxiv.org/abs/2607.29106 · Spark 2.0: https://www.worldlabs.ai/blog/spark-2.0
- Vastra Kalpana: https://11tict4sd.sched.com/event/2Q1ty/vastra-kalpana-ai-driven-generative-model-for-saree-design-creation
- TalkSketch: https://arxiv.org/html/2511.05817v1
