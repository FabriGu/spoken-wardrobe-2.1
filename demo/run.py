"""Spoken Wardrobe 2026 demo: speech -> prompt -> garment image -> overlay on a body video.

    venv/bin/python demo/run.py                 # fixtures/speech.wav + fixtures/body.mp4
    venv/bin/python demo/run.py --mic           # speak for 10 s instead
    venv/bin/python demo/run.py --text "a green velvet coat" --serve   # + browser viewer

Writes output/demo/<timestamp>/{garment.png, garment.json, overlay.mp4, screenshot.jpg, timings.json}.
Everything runs locally (whisper-base, Ollama llama3.2 if running, sd-turbo on MPS, MediaPipe).
"""
import argparse
import json
import re
import subprocess
import sys
import time
import urllib.request
import webbrowser
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from overlay import (body_anchors, composite, cutout, garment_kind, garment_rig,  # noqa: E402
                     occlude, silhouette_mask, smooth)  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
POSE_MODEL = ROOT / "models" / "pose_landmarker.task"
POSE_URL = ("https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
            "pose_landmarker_heavy/float16/latest/pose_landmarker_heavy.task")
OLLAMA = "http://localhost:11434"
SR = 16000
RECORD_SECONDS = 10   # fixed length: Whisper behaves best on consistent clips (project rule)
SEED = 100            # project default seed

timings = {}


def timed(name):
    class T:
        def __enter__(self):
            self.t = time.perf_counter()

        def __exit__(self, *exc):
            timings[name] = round(time.perf_counter() - self.t, 3)
            print(f"  [{name}] {timings[name]:.2f}s")
    return T()


def load_audio(path):
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1",
                          "-ar", str(SR), "-"], capture_output=True, check=True)
    return np.frombuffer(out.stdout, np.float32)


def record_mic():
    import sounddevice as sd
    print(f"Recording {RECORD_SECONDS}s — describe a garment now...")
    audio = sd.rec(RECORD_SECONDS * SR, samplerate=SR, channels=1, dtype="float32")
    sd.wait()
    return audio[:, 0]


def transcribe(audio):
    from transformers import pipeline
    asr = pipeline("automatic-speech-recognition", model="openai/whisper-base", device="cpu")
    return asr({"raw": audio, "sampling_rate": SR})["text"].strip()


def strip_filler(text):
    """'I want a red silk jacket.' -> 'red silk jacket'"""
    t = re.sub(r"^\W*(i('d| would)? (want|like|wish for)|give me|make me|show me|can i (get|have))\s+",
               "", text.strip(), flags=re.I)
    return re.sub(r"^(a|an|some)\s+", "", t, flags=re.I).rstrip(" .!?")


def describe_garment(transcript):
    """Ollama (local LLM) rewrites the transcript into a garment description; template fallback."""
    try:
        body = json.dumps({"model": "llama3.2", "stream": False, "prompt":
                           "Rewrite this as a short visual description of ONE garment "
                           "(max 15 words, no preamble, no quotes): " + transcript}).encode()
        req = urllib.request.Request(OLLAMA + "/api/generate", body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as r:  # ponytail: busy/cold Ollama falls back to template
            desc = json.loads(r.read())["response"].strip().strip('"')
        if not desc:
            raise ValueError("empty LLM response")
        return desc, "ollama:llama3.2"
    except (OSError, KeyError, ValueError) as e:   # not running / busy / model missing / empty
        print(f"  Ollama unavailable ({e.__class__.__name__}); using transcript as-is")
        return strip_filler(transcript), "template"


def generate_garment(desc, kind, size=512):
    """sd-turbo: 1-step fabric close-up -> paste into a garment silhouette on white -> 4-step img2img
    (strength 0.6) so it gains collar/seams/buttons but keeps the silhouette."""
    import torch
    from diffusers import AutoPipelineForImage2Image, AutoPipelineForText2Image
    from PIL import Image
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    t2i = AutoPipelineForText2Image.from_pretrained(
        "stabilityai/sd-turbo", torch_dtype=torch.float16 if device == "mps" else torch.float32).to(device)
    i2i = AutoPipelineForImage2Image.from_pipe(t2i)
    for p in (t2i, i2i):
        p.set_progress_bar_config(disable=True)
    gen = lambda: torch.Generator("cpu").manual_seed(SEED)  # noqa: E731
    t = time.perf_counter()
    tex = np.array(t2i(f"close-up fabric of a {desc}", num_inference_steps=1, guidance_scale=0.0,
                       height=size, width=size, generator=gen()).images[0].convert("RGB"))
    mask = silhouette_mask(kind, size)
    init = np.where(mask[..., None] > 0, tex, 255).astype(np.uint8)
    prompt = f"a {desc}, flat lay product photo, front view, isolated on white background"
    img = i2i(prompt, image=Image.fromarray(init), strength=0.6, num_inference_steps=4,
              guidance_scale=0.0, generator=gen()).images[0]
    timings["sd_turbo_inference_only"] = round(time.perf_counter() - t, 3)
    return np.array(img.convert("RGB")), mask, prompt


def pose_landmarker():
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision
    if not POSE_MODEL.exists():
        POSE_MODEL.parent.mkdir(exist_ok=True)
        print(f"  downloading {POSE_URL}")
        urllib.request.urlretrieve(POSE_URL, POSE_MODEL)
    opts = vision.PoseLandmarkerOptions(base_options=BaseOptions(model_asset_path=str(POSE_MODEL)),
                                        running_mode=vision.RunningMode.VIDEO, num_poses=1,
                                        output_segmentation_masks=True)
    return mp, vision.PoseLandmarker.create_from_options(opts)


def overlay_video(video, rgba, rig, out_path, caption, max_frames=0):
    mp, landmarker = pose_landmarker()
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise FileNotFoundError(f"cannot open video {video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    tmp = out_path.with_suffix(".raw.mp4")
    writer = cv2.VideoWriter(str(tmp), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
    dst, i, hit, occ, frames = None, 0, 0, 0, []
    pose_t = 0.0
    while True:
        ok, frame = cap.read()
        if not ok or (max_frames and i >= max_frames):
            break
        t = time.perf_counter()
        res = landmarker.detect_for_video(
            mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)),
            int(i * 1000 / fps))
        pose_t += time.perf_counter() - t
        new = None
        if res.pose_landmarks:
            new = body_anchors([[p.x, p.y, p.visibility] for p in res.pose_landmarks[0]], w, h)
            if new is not None:
                dst, hit = smooth(dst, new), hit + 1
        if dst is not None:   # ponytail: hold last pose when tracking drops; fade-out if it looks bad
            raw = frame
            frame = composite(frame, rgba, rig, dst)
            if new is not None and res.segmentation_masks:   # raw points: the mask is this frame's, not smoothed
                frame = occlude(frame, raw, res.segmentation_masks[0].numpy_view(), new)
                occ += 1
        cv2.putText(frame, caption[:60], (10, h - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        writer.write(frame)
        frames.append(frame)
        i += 1
    cap.release()
    writer.release()
    landmarker.close()
    if i == 0:
        raise RuntimeError(f"no frames read from {video}")
    # re-encode to H.264 so browsers can play it
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-c:v", "libx264", "-pix_fmt",
                    "yuv420p", str(out_path)], check=True)
    tmp.unlink()
    timings["pose_ms_per_frame"] = round(1000 * pose_t / i, 1)
    timings["frames"], timings["frames_with_pose"], timings["frames_occluded"] = i, hit, occ
    return frames[i // 2]


def serve(out_dir, video):
    import functools
    import http.server
    import threading
    port = 8090
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    rel = out_dir.relative_to(ROOT)
    try:
        vid = "/" + str(Path(video).resolve().relative_to(ROOT))
    except ValueError:   # the server only exposes the repo, so fall back to the live camera
        print(f"  {video} is outside the repo; viewer will use the webcam")
        vid = "webcam"
    url = f"http://127.0.0.1:{port}/demo/web/?garment=/{rel}/garment.png&video={vid}"
    print(f"\nBrowser viewer: {url}\n(add &video=webcam for the live camera; Ctrl-C to stop)")
    webbrowser.open(url)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        srv.shutdown()


assert strip_filler("I want a red silk jacket with gold embroidery.") == "red silk jacket with gold embroidery"
assert strip_filler("Give me an orange hoodie") == "orange hoodie"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--audio", default=str(ROOT / "fixtures/speech.wav"))
    ap.add_argument("--mic", action="store_true", help="record 10 s from the default mic")
    ap.add_argument("--text", help="skip ASR and use this description")
    ap.add_argument("--video", default=str(ROOT / "fixtures/body.mp4"))
    ap.add_argument("--serve", action="store_true", help="open the browser viewer afterwards")
    ap.add_argument("--out", help="output dir (default output/demo/<timestamp>)")
    ap.add_argument("--max-frames", type=int, default=0, help="stop after N video frames (0 = all)")
    args = ap.parse_args()

    out_dir = Path(args.out).resolve() if args.out else ROOT / "output/demo" / datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()

    if args.text:
        transcript = args.text
    else:
        with timed("asr_whisper_base"):
            transcript = transcribe(record_mic() if args.mic else load_audio(args.audio))
    print(f"Transcript: {transcript!r}")
    if not transcript:
        sys.exit("Empty transcript — nothing to generate. Speak louder or pass --text.")

    with timed("prompt"):
        desc, prompt_src = describe_garment(transcript)
    print(f"Garment ({prompt_src}): {desc}")

    kind = garment_kind(desc + " " + transcript)
    with timed("garment_sd_turbo_total"):
        rgb, mask, sd_prompt = generate_garment(desc, kind)
    cv2.imwrite(str(out_dir / "garment_raw.png"), rgb[:, :, ::-1])
    with timed("cutout"):
        rgba = cutout(rgb)
        # keep only what's inside the (slightly grown) silhouette
        grown = cv2.GaussianBlur(cv2.dilate(mask, np.ones((9, 9), np.uint8)), (7, 7), 0)
        rgba[:, :, 3] = np.minimum(rgba[:, :, 3], grown)
        rig = garment_rig(kind, rgb.shape[0])
    cv2.imwrite(str(out_dir / "garment.png"), rgba[:, :, [2, 1, 0, 3]])
    (out_dir / "garment.json").write_text(json.dumps({
        "transcript": transcript, "description": desc, "prompt_source": prompt_src,
        "sd_prompt": sd_prompt, "kind": kind, **rig}, indent=2))

    with timed("overlay_video"):
        shot = overlay_video(args.video, rgba, rig, out_dir / "overlay.mp4", desc, args.max_frames)
    cv2.imwrite(str(out_dir / "screenshot.jpg"), shot)

    timings["total"] = round(time.perf_counter() - t0, 3)
    timings["device"] = "Apple M5 / MPS"
    (out_dir / "timings.json").write_text(json.dumps(timings, indent=2))
    print(json.dumps(timings, indent=2))
    print(f"\nSaved: {out_dir}")
    if args.serve:
        serve(out_dir, args.video)


if __name__ == "__main__":
    main()
