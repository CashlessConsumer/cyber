#!/usr/bin/env python3
"""TN RDPR SNA explainer — 7 scene cards + edge-tts narration -> 1280x720 MP4."""
import subprocess, sys, json
from pathlib import Path

D = Path("/home/workspace/Projects/cyber/video-tnrdpr")
CARDS = D / "cards"
OUT = D / "tn-rdpr-sna-explainer.mp4"
VOICE = "en-IN-NeerjaNeural"
RATE = "+12%"
PAD_HEAD = 0.4   # silence before narration in each scene
PAD_TAIL = 0.6   # silence after narration in each scene
PAD_LAST = 1.4

SEGMENTS = [
    "Twenty two point three crore rupees walked out of a Tamil Nadu government account. Forty six debits, nineteen days, from the nodal account that pays rural health grants.",
    "The money sat in the state's Single Nodal Account at HDFC Bank. Someone with portal access raised forty six transfers to accounts with nothing to do with healthcare.",
    "The portal is not government infrastructure. It is SQUAREUP, a commercial product by LeadWinner Corp of Hyderabad, running on the vendor's own domain.",
    "We read that portal from the outside. Its login page ships the keys that encrypt your password, right inside the browser bundle. Anyone can read them. That is encryption theatre, not security.",
    "And since the arrests, the money engine behind the portal has been answering forty four. The shell still shows a login form that cannot log in.",
    "Here is the uncomfortable part. The software that moved government money holds no R B I licence. Instruction software does not need one. The bank carries the regulator's outsourcing rules instead.",
    "The fix already exists: release money just in time, not months ahead. Idle balances are what thieves eat. Full verification at cyber dot cashlessconsumer dot in.",
]

def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"FAILED: {' '.join(map(str,cmd[:6]))}\n{r.stderr[-600:]}")
    return r

def dur(p):
    r = subprocess.run(["ffprobe","-v","error","-show_entries","format=duration",
                        "-of","default=nw=1:nk=1",str(p)],capture_output=True,text=True)
    return float(r.stdout.strip())

audios, vsegs = [], []
t = 0.0
for i, text in enumerate(SEGMENTS, 1):
    a = CARDS / f"seg{i}.mp3"
    sh(["edge-tts","--text",text,"--write-media",str(a),"--voice",VOICE,"--rate",RATE])
    if a.stat().st_size < 5000:
        sys.exit(f"seg{i} TTS suspiciously small")
    d = dur(a)
    tail = PAD_LAST if i == len(SEGMENTS) else PAD_TAIL
    total = PAD_HEAD + d + tail
    # video segment: still image, exact scene length, 30fps yuv420p
    vs = CARDS / f"vseg{i}.mp4"
    sh(["ffmpeg","-y","-loop","1","-framerate","30","-t",f"{total:.3f}",
        "-i",str(CARDS/f"card{i}.png"),
        "-vf","scale=1280:720,format=yuv420p","-c:v","libx264","-preset","fast","-crf","20",str(vs)])
    audios.append((a,total)); t += total
    print(f"scene {i}: tts {d:.2f}s scene {total:.2f}s")

# concat audio with exact silences
sil_files = []
for i,(a,total) in enumerate(audios,1):
    d = dur(a)
    head = CARDS/f"sil{i}h.wav"; tailw = CARDS/f"sil{i}t.wav"
    sh(["ffmpeg","-y","-f","lavfi","-t",f"{PAD_HEAD:.3f}","-i","anullsrc=r=24000:cl=mono",str(head)])
    sh(["ffmpeg","-y","-f","lavfi","-t",f"{(total-PAD_HEAD-d):.3f}","-i","anullsrc=r=24000:cl=mono",str(tailw)])
    mp = CARDS/f"seg{i}m.wav"
    sh(["ffmpeg","-y","-i",str(a),"-ar","24000","-ac","1",str(mp)])
    sil_files += [head,mp,tailw]

concat_list = CARDS/"audio_list.txt"
concat_list.write_text("".join(f"file '{p}'\n" for p in sil_files))
final_audio = D/"narration.m4a"
sh(["ffmpeg","-y","-f","concat","-safe","0","-i",str(concat_list),
    "-c:a","aac","-b:a","128k",str(final_audio)])

vlist = CARDS/"video_list.txt"
vlist.write_text("".join(f"file '{CARDS}/vseg{i}.mp4'\n" for i in range(1,len(SEGMENTS)+1)))
sh(["ffmpeg","-y","-f","concat","-safe","0","-i",str(vlist),"-i",str(final_audio),
    "-c:v","copy","-c:a","copy","-movflags","+faststart",
    "-shortest",str(OUT)])

vd, ad = dur(OUT), dur(final_audio)
print(f"video {vd:.2f}s audio {ad:.2f}s -> {OUT}")
assert abs(vd-ad) < 0.5, "A/V drift"
print(f"OK {OUT} {OUT.stat().st_size//1024}KB")
