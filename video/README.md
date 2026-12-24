# "How FinSight Works" explainer video

`finsight-how-it-works.mp4`: 1920×1080, 30 fps, 75.5 s, H.264 + AAC, narrated, subtitles burned in.
`finsight-how-it-works.srt`: the same subtitles as a separate file (for players and video sites).

Story: 01 upload and confirm a statement → 02 know what's safe to spend → 03 set a goal and see when you'll get there → 04 ask "what if?" → 05 advice you can trust (product questions are referred to a SEBI-registered investment adviser) → pricing → closing.

The pricing scene is a designed card, not a site screen (the site has no Pricing page yet). It shows the proposed launch pricing (Free ₹0, Plus ₹149/month or ₹999/year), labelled as proposed and pending approval, with Plus marked Coming soon. Update it when the team approves or changes prices.

Every screen in the video is the live site (https://finsight-intake-scenario.vercel.app), recorded frame by frame in a headless browser:
demo-mode sign-in → setup → real upload of `sample_statements/01_salaried_stable.pdf` → snapshot check → dashboard → "How much can I spend safely this month?" → a car goal (₹8,00,000 by December 2028) → "What if my salary increases by ₹10,000?" → the Compliance Guard page with "Which mutual fund should I start a SIP in?".
The person ("Aarav") and the statement are the repo's fictional sample data.

Rebuild (from `source/`):

1. `node capture.js $PWD/cap`: records the live site (the site's own demo mode is forced by answering `/api/config` with `{}`).
2. `python3 vo.py $PWD`: voiceover (lines in `vo.json`) with Kokoro TTS (`pip install kokoro-onnx`, model files from the kokoro-onnx GitHub releases in `tts/`).
3. `node render.js`: composes `frames/` from `film.html` (the intro, step titles, camera moves, montage and end card).
4. `python3 audio.py $PWD`: voice, plus an original synthesized music bed and sound effects, mixed into `mix.wav`.
5. `ffmpeg -framerate 30 -i frames/%05d.jpg -i mix.wav -c:v libx264 -crf 18 -pix_fmt yuv420p -af loudnorm=I=-16:TP=-1.5 -c:a aac -b:a 192k -shortest out.mp4`
