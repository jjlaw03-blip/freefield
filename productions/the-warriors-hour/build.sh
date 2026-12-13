#!/usr/bin/env bash
# Cuts THE WARRIOR'S HOUR together: 5 shots of 5 s, the end card (7 s), the voiceover over the score.
#
#   bash build.sh <work dir> <out.mp4>
#
# The work dir holds shots/s1.mp4 … s5.mp4 (Wan 2.2, 16 fps), vo/vo1.mp3 (line 1) and vo/vo2.mp3 (lines 2-6),
# score.wav (python score.py) and endcard/ (python endcard.py). Output: 1280x720, 24 fps, H.264 + AAC, 32 s.
set -euo pipefail
W="$1"; OUT="$2"
FONT=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf
TMP="$W/build"; mkdir -p "$TMP"

# 1. Each shot: 24 fps, exactly 5 s, a light grade and 2.39:1 bars.
for i in 1 2 3 4 5; do
  ffmpeg -v error -y -i "$W/shots/s$i.mp4" -an -vf "\
scale=1280:720:flags=lanczos,fps=24,trim=duration=5,setpts=PTS-STARTPTS,\
eq=contrast=1.06:saturation=1.08,\
drawbox=x=0:y=0:w=iw:h=92:color=black:t=fill,drawbox=x=0:y=ih-92:w=iw:h=92:color=black:t=fill" \
    -c:v libx264 -crf 16 -pix_fmt yuv420p "$TMP/s$i.mp4"
done

# Title over the first shot (from a file: the apostrophe would break the filter's quoting).
printf "THE WARRIOR'S HOUR" > "$TMP/title.txt"
ffmpeg -v error -y -i "$TMP/s1.mp4" -vf "\
fade=t=in:st=0:d=0.8,\
drawtext=fontfile=$FONT:textfile=$TMP/title.txt:fontsize=40:fontcolor=white:x=(w-text_w)/2:y=h-150:\
alpha='if(lt(t\,1)\,0\,if(lt(t\,1.6)\,(t-1)/0.6\,if(lt(t\,3.8)\,1\,if(lt(t\,4.4)\,(4.4-t)/0.6\,0))))'" \
  -c:v libx264 -crf 16 -pix_fmt yuv420p "$TMP/s1t.mp4"

# 2. End card: the background pushes in, the text fades in, 7 s.
ffmpeg -v error -y -loop 1 -t 7 -framerate 24 -i "$W/endcard/endcard_bg.png" -loop 1 -t 7 -framerate 24 -i "$W/endcard/endcard_text.png" \
  -filter_complex "\
[0]scale=2560:1440,zoompan=z='1+0.05*on/168':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1280x720:fps=24[bg];\
[1]format=rgba,fade=t=in:st=0.5:d=1.0:alpha=1[tx];\
[bg][tx]overlay=0:0,fade=t=out:st=6.4:d=0.6,format=yuv420p[v]" \
  -map "[v]" -c:v libx264 -crf 16 "$TMP/end.mp4"

# 3. Picture: cuts between the shots, a dissolve from the dawn shot into the end card.
ffmpeg -v error -y -i "$TMP/s1t.mp4" -i "$TMP/s2.mp4" -i "$TMP/s3.mp4" -i "$TMP/s4.mp4" -i "$TMP/s5.mp4" -i "$TMP/end.mp4" \
  -filter_complex "\
[0][1][2][3][4]concat=n=5:v=1:a=0[shots];\
[shots]tpad=stop_mode=clone:stop_duration=0.5,settb=AVTB,fps=24[sp];\
[5]settb=AVTB,fps=24[e];\
[sp][e]xfade=transition=fade:duration=0.5:offset=25[v]" \
  -map "[v]" -c:v libx264 -crf 17 -pix_fmt yuv420p "$TMP/picture.mp4"

# 4. Sound: the lines cut from the TTS takes and placed on the cut, a little room on the voice,
#    the score ducked under it, then -14 LUFS.
V2="$W/vo/vo2.mp3"
ffmpeg -v error -y -i "$W/vo/vo1.mp3" -i "$V2" -i "$V2" -i "$V2" -i "$V2" -i "$V2" -i "$W/score.wav" \
  -filter_complex "\
[0]adelay=400|400[l1];\
[1]atrim=0:2.25,asetpts=N/SR/TB,adelay=6000|6000[l2];\
[2]atrim=3.5:6.35,asetpts=N/SR/TB,adelay=10800|10800[l3];\
[3]atrim=7.05:9.15,asetpts=N/SR/TB,adelay=16000|16000[l4];\
[4]atrim=10.1:12.6,asetpts=N/SR/TB,adelay=21000|21000[l5];\
[5]atrim=12.65:19.3,asetpts=N/SR/TB,adelay=24900|24900[l6];\
[l1][l2][l3][l4][l5][l6]amix=inputs=6:normalize=0,aformat=channel_layouts=stereo,\
highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=5:release=120,aecho=0.8:0.5:40|70:0.18|0.10,volume=1.6,asplit=2[vo][key];\
[6]apad=whole_dur=32,volume=0.8[mus];\
[mus][key]sidechaincompress=threshold=0.04:ratio=6:attack=20:release=350[duck];\
[duck][vo]amix=inputs=2:normalize=0,atrim=0:32,loudnorm=I=-14:TP=-1.5:LRA=9[a]" \
  -map "[a]" -c:a pcm_s16le -ar 48000 "$TMP/sound.wav"

# 5. Together.
ffmpeg -v error -y -i "$TMP/picture.mp4" -i "$TMP/sound.wav" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k \
  -t 32 -movflags +faststart "$OUT"
ffprobe -v error -show_entries format=duration:stream=codec_name,width,height,r_frame_rate -of compact "$OUT"
