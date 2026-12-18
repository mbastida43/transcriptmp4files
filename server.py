"""Free Transcription MP4 - servidor local (só stdlib).
Motor: whisper.cpp + modelos GGML, o mesmo stack do OpenWhispr (https://github.com/OpenWhispr/openwhispr).
Requer ffmpeg no PATH. Rode: python server.py  ->  http://localhost:8000
"""
import json, os, re, shutil, subprocess, sys, tempfile, threading, urllib.request, uuid, zipfile
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).parent
BIN = ROOT / "bin"
WORK = Path(tempfile.gettempdir()) / "free-transcription-mp4"
# Mesma pasta de modelos do OpenWhispr: quem já usa o app não baixa de novo.
MODELS = Path.home() / ".cache" / "openwhispr" / "whisper-models"
# Mesma lista de modelos do OpenWhispr (src/models/modelRegistryData.json)
WHISPER_MODELS = {
    "tiny": "ggml-tiny.bin", "base": "ggml-base.bin", "small": "ggml-small.bin",
    "medium": "ggml-medium.bin", "large": "ggml-large-v3.bin", "large-q5": "ggml-large-v3-q5_0.bin",
    "turbo": "ggml-large-v3-turbo.bin", "turbo-q5": "ggml-large-v3-turbo-q5_0.bin",
}
MODEL = os.environ.get("WHISPER_MODEL", "medium")
DL_LOCK = threading.Lock()  # ponytail: um download por vez, basta para uso local
WHISPER_ZIP = "https://github.com/ggml-org/whisper.cpp/releases/download/b5907/whisper-bin-x64.zip"
MODEL_URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/{}"
MAX_UPLOAD = 2 * 1024**3  # 2 GB


def download(url, dest):
    print(f"Downloading {url} ...")
    tmp = dest.with_suffix(".part")
    try:
        with urllib.request.urlopen(url, timeout=60) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
    except OSError as e:  # sem internet, timeout, HTTP 404... (URLError é OSError)
        tmp.unlink(missing_ok=True)
        raise RuntimeError("download_failed", f"{url}: {e}")
    tmp.replace(dest)


def setup():
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not found in PATH. Install it: winget install Gyan.FFmpeg")
    cli = next(BIN.rglob("whisper-cli.exe" if os.name == "nt" else "whisper-cli"), None) if BIN.exists() else None
    if not cli:
        if os.name != "nt":
            sys.exit("Not on Windows: install whisper.cpp (brew install whisper-cpp) and put whisper-cli in ./bin")
        BIN.mkdir(exist_ok=True)
        z = BIN / "whisper.zip"
        download(WHISPER_ZIP, z)
        zipfile.ZipFile(z).extractall(BIN)
        z.unlink()
        cli = next(BIN.rglob("whisper-cli.exe"))
    ensure_model(MODEL)
    WORK.mkdir(exist_ok=True)
    return cli


def ensure_model(mid):
    """Baixa o modelo na primeira vez que ele for escolhido."""
    path = MODELS / WHISPER_MODELS[mid]
    with DL_LOCK:
        if not path.exists():
            MODELS.mkdir(parents=True, exist_ok=True)
            download(MODEL_URL.format(path.name), path)
    return path


def run(cmd, on_line=None, code="ffmpeg_failed"):
    """Roda cmd lendo o stderr linha a linha (é onde ffmpeg/whisper escrevem o progresso)."""
    p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                         text=True, encoding="utf-8", errors="replace")
    tail = []
    for line in p.stderr:
        tail = (tail + [line])[-20:]
        if on_line:
            on_line(line)
    if p.wait():
        raise RuntimeError(code, "".join(tail)[-800:])  # código traduzido na página + saída bruta da ferramenta


def duration(path):
    """Duração em segundos (0 se o ffprobe não souber)."""
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout.strip()
    try:
        return float(out)
    except ValueError:
        return 0


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, ctype="application/json", extra=None):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    # Resposta em streaming: uma linha JSON por evento ({"pct": n} ... resultado final).
    def stream(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()
        self.streaming, self.last_pct = True, -1

    def emit(self, obj):
        self.wfile.write(json.dumps(obj).encode() + b"\n")
        self.wfile.flush()

    def progress(self, pct):
        pct = max(0, min(99, int(pct)))
        if pct > self.last_pct:
            self.last_pct = pct
            self.emit({"pct": pct})

    def job(self, q):
        jid = q.get("id", [""])[0]
        try:
            uuid.UUID(jid)  # bloqueia path traversal
        except ValueError:
            return None
        return WORK / jid

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/":
            return self.send(200, (ROOT / "index.html").read_bytes(), "text/html; charset=utf-8")
        if u.path == "/models":
            return self.send(200, {m: (MODELS / f).exists() for m, f in WHISPER_MODELS.items()})
        if u.path == "/file":
            q = parse_qs(u.query)
            ext = q.get("ext", [""])[0]
            base = self.job(q)
            f = base and base.with_suffix("." + ext)
            if ext not in ("mp3", "txt", "srt") or not f or not f.exists():
                return self.send(404, {"error": "not_found"})
            ctype = "audio/mpeg" if ext == "mp3" else "text/plain; charset=utf-8"
            return self.send(200, f.read_bytes(), ctype,
                             {"Content-Disposition": f'attachment; filename="transcricao.{ext}"'})
        self.send(404, {"error": "not found"})

    def do_POST(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        self.streaming = False
        try:
            if u.path == "/convert":  # Stage 1: MP4 -> MP3
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= MAX_UPLOAD:
                    return self.send(413, {"error": "too_big"})
                jid = str(uuid.uuid4())
                mp4 = WORK / f"{jid}.mp4"
                with open(mp4, "wb") as f:
                    left = size
                    while left:
                        chunk = self.rfile.read(min(left, 1 << 20))
                        if not chunk:
                            break
                        f.write(chunk)
                        left -= len(chunk)
                total = duration(mp4)
                self.stream()

                def on_line(line):  # ffmpeg -progress: out_time_us=123456
                    m = re.match(r"out_time_us=(\d+)", line)
                    if m and total:
                        self.progress(int(m[1]) / 1e4 / total)
                try:
                    run(["ffmpeg", "-y", "-nostats", "-loglevel", "error", "-progress", "pipe:2", "-i", str(mp4),
                         "-vn", "-ac", "1", "-b:a", "128k", str(WORK / f"{jid}.mp3")], on_line)
                finally:
                    mp4.unlink(missing_ok=True)
                return self.emit({"pct": 100, "id": jid})

            if u.path == "/transcribe":  # Stage 2: MP3 -> TXT + SRT
                base = self.job(q)
                if not base or not base.with_suffix(".mp3").exists():
                    return self.send(404, {"error": "no_mp3"})
                opts = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0)) or 0) or b"{}")
                lang = str(opts.get("lang", "auto"))
                if not re.fullmatch(r"auto|[a-z]{2,3}", lang):
                    lang = "auto"
                mid = opts.get("model", MODEL)
                if mid not in WHISPER_MODELS:
                    return self.send(400, {"error": "bad_model"})
                self.stream()
                model = ensure_model(mid)
                extra = ["-tr"] if opts.get("translate") else []
                prompt = str(opts.get("prompt", "")).strip()[:500]  # dicionário/vocabulário
                if prompt:
                    extra += ["--prompt", prompt]
                wav = base.with_suffix(".wav")  # whisper.cpp quer WAV 16 kHz mono
                run(["ffmpeg", "-y", "-i", str(base.with_suffix(".mp3")), "-ar", "16000", "-ac", "1", str(wav)])
                try:
                    run([str(CLI), "-m", str(model), "-f", str(wav), "-l", lang, *extra, "-pp",
                         "-otxt", "-osrt", "-of", str(base), "-t", str(os.cpu_count() or 4)],
                        lambda line: (m := re.search(r"progress\s*=\s*(\d+)%", line)) and self.progress(int(m[1])), "whisper_failed")
                finally:
                    wav.unlink(missing_ok=True)
                return self.emit({"pct": 100, "text": base.with_suffix(".txt").read_text("utf-8", "replace")})
        except Exception as e:
            err = {"error": e.args[0], "detail": e.args[1]} if isinstance(e, RuntimeError) and len(e.args) == 2 else {"error": str(e)}
            return self.emit(err) if self.streaming else self.send(500, err)
        self.send(404, {"error": "not found"})


if __name__ == "__main__":
    try:
        CLI = setup()
    except RuntimeError as e:
        sys.exit(f"Download failed, check your internet connection: {e.args[-1]}")
    port = int(os.environ.get("PORT", 8000))
    print(f"Free Transcription MP4 at http://localhost:{port}  (model: {MODEL})")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
