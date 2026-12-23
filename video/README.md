# "How FinSight Works" explainer video

`finsight-how-it-works.mp4`: 1920×1080, 30 fps, 73 s, H.264 + AAC, narrated.

Every screen in the video is the live site (https://finsight-intake-scenario.vercel.app), recorded frame by frame in a headless browser:
demo-mode sign-in → setup → real upload of `sample_statements/01_salaried_stable.pdf` → snapshot check → dashboard → "Explain my month" → the what-if "What if my salary increases by ₹10,000?".
The person ("Aarav") and the statement are the repo's fictional sample data.

Rebuild (from `source/`):

1. `node capture.js $PWD/cap`: records the live site (the site's own demo mode is forced by answering `/api/config` with `{}`).
2. `python3 vo.py $PWD`: voiceover with Kokoro TTS (`pip install kokoro-onnx`, model files from the kokoro-onnx GitHub releases in `tts/`).
3. `node render.js`: composes `frames/` from `film.html` (the intro, step titles, camera moves, montage and end card).
4. `python3 audio.py $PWD`: voice, plus an original synthesized music bed and sound effects, mixed into `mix.wav`.
5. `ffmpeg -framerate 30 -i frames/%05d.jpg -i mix.wav -c:v libx264 -crf 18 -pix_fmt yuv420p -af loudnorm=I=-16:TP=-1.5 -c:a aac -b:a 192k -shortest out.mp4`
