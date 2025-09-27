from flask import Flask, render_template, request, send_file, redirect, url_for, flash
import os, subprocess, re, shutil
from pathlib import Path
import uuid

app = Flask(__name__)
app.secret_key = "your_secret_key"

BASE_DIR = Path(__file__).resolve().parent
TEMP_DIR = BASE_DIR / "temp_downloads"
OUTPUT_DIR = BASE_DIR / "downloads"
TEMP_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

def clean_filename(name):
    name = re.sub(r'[\\/*?:"<>|]', "", name)
    name = re.sub(r'\s+', "_", name)
    return name.strip("_")

@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        link = request.form.get("youtube_url")
        if not link:
            flash("❌ 링크를 입력하세요!")
            return redirect(url_for("index"))

        unique_id = str(uuid.uuid4())[:8]
        temp_path = TEMP_DIR / f"{unique_id}_%(title)s.%(ext)s"

        command = [
            "yt-dlp",
            "--no-playlist",
            "-f", "bestaudio",
            "--write-thumbnail",
            "-o", str(temp_path),
            link
        ]

        try:
            subprocess.run(command, check=True)
        except subprocess.CalledProcessError:
            flash("❌ 다운로드 실패 (yt-dlp 오류)")
            return redirect(url_for("index"))

        for file in TEMP_DIR.iterdir():
            if file.suffix.lower() in [".webm", ".m4a", ".mp4", ".opus", ".flac"]:
                base_stem = file.stem
                mp3_name = clean_filename(base_stem) + ".mp3"
                mp3_path = OUTPUT_DIR / mp3_name

                thumbnail_path = None
                for ext in [".jpg", ".jpeg", ".png", ".webp"]:
                    candidate = TEMP_DIR / (base_stem + ext)
                    if candidate.exists():
                        thumbnail_path = candidate
                        break

                if thumbnail_path:
                    ffmpeg_cmd = [
                        "ffmpeg", "-y", "-i", str(file), "-i", str(thumbnail_path),
                        "-map", "0:a", "-map", "1",
                        "-c:a", "libmp3lame", "-b:a", "192k",
                        "-id3v2_version", "3",
                        "-metadata:s:v", "title=Album cover",
                        "-metadata:s:v", "comment=Cover (front)",
                        str(mp3_path)
                    ]
                else:
                    ffmpeg_cmd = [
                        "ffmpeg", "-y", "-i", str(file),
                        "-vn", "-ab", "192k", "-ar", "44100",
                        str(mp3_path)
                    ]

                try:
                    subprocess.run(ffmpeg_cmd, check=True)
                    shutil.rmtree(TEMP_DIR)
                    TEMP_DIR.mkdir(exist_ok=True)
                    return render_template("result.html", filename=mp3_name)
                except subprocess.CalledProcessError:
                    flash("❌ 변환 실패 (ffmpeg 오류)")
                    return redirect(url_for("index"))

    return render_template("index.html")

@app.route("/download/<filename>")
def download_file(filename):
    path = OUTPUT_DIR / filename
    if path.exists():
        return send_file(path, as_attachment=True)
    else:
        flash("❌ 파일이 존재하지 않습니다.")
        return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(debug=True)
