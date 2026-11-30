#!/usr/bin/env bash
# Benign workload for the instrumented GPAC: media of GPAC's own test suite
# (github.com/gpac/testsuite, directory media/; the oss-fuzzers directory is not used).
# Usage: run_gpac.sh <gpac-build> <testsuite> <out-dir>
set -u
B=$(realpath "$1")/bin/gcc; M=$(realpath "$2")/media; O=$(realpath "$3"); T="$O/tmp"
rm -rf "$T" "$O"/pairs.log.*; mkdir -p "$T"; export DYNTRACE_OUT="$O/pairs.log"
mp4box() { timeout 30 "$B/MP4Box" "$@" >/dev/null 2>&1; }
gpac() { timeout 30 "$B/gpac" "$@" >/dev/null 2>&1; }
A="$M/auxiliary_files"
export B M T; export -f mp4box gpac
exercise() {  # every read/dump/rewrite mode on one ISO file
  local f="$1" d="$1.d"; mkdir -p "$d"
  mp4box -info "$f"; mp4box -info 1 "$f"; mp4box -diso "$f" -out "$d/boxes.xml"; mp4box -dts "$f" -out "$d/dts.txt"
  mp4box -std -dnal 1 "$f"; mp4box -dcr "$f" -out "$d/dcr.xml"; mp4box -drtp "$f" -out "$d/rtp.xml"
  mp4box -frag 1000 "$f" -out "$d/frag.mp4"; mp4box -info "$d/frag.mp4"; mp4box -diso "$d/frag.mp4" -out "$d/fragboxes.xml"
  mp4box -dash 1000 -profile live "$f" -out "$d/dash.mpd"; mp4box -dash 1000 -profile onDemand "$f" -out "$d/od.mpd"
  mp4box -hint "$f" -out "$d/hint.mp4"; mp4box -unhint "$d/hint.mp4"; mp4box -inter 500 "$f" -out "$d/inter.mp4"; mp4box -flat "$f" -out "$d/flat.mp4"
  mp4box -raw 1 "$f" -out "$d/raw1"; mp4box -raw 2 "$f" -out "$d/raw2"; mp4box -ttxt 1 "$f" -out "$d/t.ttxt"; mp4box -srt 1 "$f" -out "$d/t.srt"
  mp4box -split 1 "$f" -out "$d/split.mp4"; mp4box -rem 1 "$f" -out "$d/rem.mp4"; mp4box -lang 1=fra "$f" -out "$d/lang.mp4"
  mp4box -brand iso6 -ab dash "$f" -out "$d/brand.mp4"; mp4box -itags album=test:artist=x "$f" -out "$d/tags.mp4"; mp4box -info "$d/tags.mp4"
  mp4box -crypt "$M/encryption/cenc.xml" "$f" -out "$d/crypt.mp4"; mp4box -info "$d/crypt.mp4"
  gpac -i "$f" inspect:deep:log="$d/inspect.txt"; gpac -i "$f" -o "$d/out.ts"; gpac -i "$d/out.ts" inspect:log="$d/ts.txt"
  gpac -i "$f" -o "$d/remux.mp4"; gpac -i "$d/dash.mpd" inspect:log="$d/dashin.txt"
}
for f in "$A"/*.aac "$A"/*.h264 "$A"/*.hvc "$A"/*.mp3 "$A"/*.av1 "$A"/*.ivf "$A"/*.cmp "$A"/*.srt "$A"/*.ttxt "$A"/*.jpg "$A"/*.png "$A"/*.iamf "$A"/*.ssa "$A"/*.sub "$M"/webvtt/*.vtt "$M"/ttml/*.ttml; do
  [ -f "$f" ] || continue
  out="$T/$(basename "$f").mp4"
  mp4box -add "$f" -new "$out"
done
mp4box -add "$A/enst_video.h264" -add "$A/enst_audio.aac" -add "$A/subtitle.srt" -new "$T/av.mp4"
mp4box -add "$A/counter.hvc" -add "$A/count_english.mp3":lang=en -add "$A/count_french.mp3":lang=fr -new "$T/av2.mp4"
mp4box -cat "$T/av.mp4" -cat "$T/av.mp4" -new "$T/cat.mp4"
export -f exercise
find "$T" -maxdepth 1 -name "*.mp4" -size +0 | sort | xargs -d '\n' -P 16 -I{} bash -c 'exercise "$1"' _ {}
# scene descriptions: encode to MP4, decode back
scene() {
  local out="$T/scene.$(basename "$1").mp4"
  mp4box -mp4 "$1" -out "$out"
  [ -s "$out" ] && { mp4box -info "$out"; mp4box -diso "$out" -out "$out.xml"; mp4box -bt "$out" -out "$out.bt"; mp4box -xmt "$out" -out "$out.xmt"; mp4box -stat "$out"; }
  rm -f "$out"*
}
export -f scene
ls "$M"/bifs/*.bt "$M"/bifs/*.xmt "$M"/laser/*.xml "$M"/x3d/*.x3d "$M"/svg/*.svg 2>/dev/null | head -400 | xargs -d '\n' -P 16 -I{} bash -c 'scene "$1"' _ {}
rm -rf "$T"
echo "distinct pairs: $(cat "$O"/pairs.log.* | sort -u | wc -l)"
