#!/usr/bin/env bash
# One frame per scene (6 s after the scene starts) into out/frames/, for checking the video.
set -euo pipefail
cd "$(dirname "$0")/out"
mkdir -p frames
for n in $(seq 0 11); do
  t=$(node -e "const s=require('./scenes.json').find(x=>x.n==$n);console.log(Math.min(s.t+6,+process.argv[1]-1.5))" "$(/opt/homebrew/bin/ffprobe -v error -show_entries format=duration -of csv=p=0 demo.mp4)")
  /opt/homebrew/bin/ffmpeg -loglevel error -y -ss "$t" -i demo.mp4 -frames:v 1 frames/s$n.png
done
