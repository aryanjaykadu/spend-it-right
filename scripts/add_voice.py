"""Puts a recorded voice on the demo video: python scripts/add_voice.py <your recording>. Takes any audio or video file; needs ffmpeg.

The picture stays as it is. The recording should start when the video starts.
"""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SILENT, OUT = ROOT / "dist" / "voiceover" / "video_without_voice.mp4", ROOT / "reports" / "demo_video.mp4"


def seconds(f): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(f)], capture_output=True, text=True, check=True).stdout)


def main(voice, out=OUT):
    v, a = seconds(SILENT), seconds(voice)
    print(f"video {v:.0f} s, recording {a:.0f} s")
    if a > v + 1: print(f"The recording is {a - v:.0f} s longer than the video. The last picture is held until you finish.")
    end = max(v, a); assert end <= 120.5, "the rules ask for a video of 2 minutes: please record a shorter one"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(SILENT), "-i", str(voice), "-filter_complex", f"[0:v]tpad=stop_mode=clone:stop_duration={max(a - v, 0):.2f}[v];[1:a]highpass=f=80,afftdn=nf=-25,loudnorm=I=-16:TP=-1.5,apad[a]", "-map", "[v]", "-map", "[a]", "-t", f"{end:.2f}",
                    "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart", str(out)], check=True)
    print(out, f"{seconds(out):.0f} s")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else OUT)
