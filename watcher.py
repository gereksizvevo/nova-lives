import os, time, sqlite3, threading, subprocess
from concurrent.futures import ThreadPoolExecutor
import httpx
from streamlink import Streamlink
import imageio_ffmpeg

DB_PATH=os.getenv("DB_PATH","/tmp/nova_live.db")
RECORDINGS_DIR=os.getenv("RECORDINGS_DIR","/tmp/nova_recordings")
BOT_TOKEN=os.getenv("TELEGRAM_BOT_TOKEN","")
CHAT_ID=os.getenv("TELEGRAM_CHAT_ID","")
POLL_SECONDS=max(60,int(os.getenv("LIVE_POLL_SECONDS","90")))
active=set()
lock=threading.Lock()
pool=ThreadPoolExecutor(max_workers=4)

def db():
    c=sqlite3.connect(DB_PATH,timeout=20)
    c.row_factory=sqlite3.Row
    return c

def telegram(message):
    if not BOT_TOKEN or not CHAT_ID: return
    try:
        httpx.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                   json={"chat_id":CHAT_ID,"text":message},timeout=15).raise_for_status()
    except Exception as exc:
        print("NOVA Telegram error:",repr(exc),flush=True)

def log_event(username,event,title=None):
    from datetime import datetime,timezone
    stamp=datetime.now(timezone.utc).isoformat()
    try:
        with db() as c:
            c.execute("INSERT INTO events(username,event_type,title,occurred_at) VALUES(?,?,?,?)",
                      (username,event,title,stamp))
            c.execute("UPDATE accounts SET last_status=?,last_event=? WHERE username=?",
                      ("live" if event=="live_started" else "offline",stamp,username))
            c.commit()
    except Exception as exc:
        print("NOVA DB event error:",repr(exc),flush=True)

def cleanup_old_files():
    os.makedirs(RECORDINGS_DIR,exist_ok=True)
    cutoff=time.time()-7*24*60*60
    for name in os.listdir(RECORDINGS_DIR):
        path=os.path.join(RECORDINGS_DIR,name)
        try:
            if os.path.isfile(path) and os.path.getmtime(path)<cutoff:
                os.remove(path)
        except OSError: pass

def record_live(username,stream):
    from datetime import datetime,timezone
    safe="".join(ch for ch in username if ch.isalnum() or ch in "._-")
    filename=f"{safe}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.mp4"
    path=os.path.join(RECORDINGS_DIR,filename)
    proc=None
    try:
        os.makedirs(RECORDINGS_DIR,exist_ok=True)
        source=stream.open()
        ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
        proc=subprocess.Popen([ffmpeg,"-hide_banner","-loglevel","error","-y",
                               "-i","pipe:0","-c","copy","-movflags","+faststart",
                               "-f","mp4",path],
                              stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL)
        telegram(f"🔴 NOVA LIVE\n@{username} yayına başladı. Kayıt başlatıldı.")
        log_event(username,"live_started","Otomatik kayıt başladı")
        while True:
            chunk=source.read(256*1024)
            if not chunk: break
            try: proc.stdin.write(chunk)
            except (BrokenPipeError,OSError): break
        try: proc.stdin.close()
        except Exception: pass
        proc.wait(timeout=30)
        if proc.returncode==0 and os.path.exists(path) and os.path.getsize(path)>100_000:
            telegram(f"✅ NOVA LIVE\n@{username} yayını bitti. Video kaydedildi: {filename}")
            log_event(username,"live_ended",f"Kayıt tamamlandı: {filename}")
        else:
            if os.path.exists(path): os.remove(path)
            telegram(f"⚠️ NOVA LIVE\n@{username} kaydı tamamlanamadı.")
            log_event(username,"live_ended","Kayıt tamamlanamadı")
    except Exception as exc:
        print(f"NOVA recorder @{username}:",repr(exc),flush=True)
        telegram(f"⚠️ NOVA LIVE\n@{username} kayıt hatası: {str(exc)[:180]}")
        log_event(username,"live_ended","Kayıt hatası")
        if os.path.exists(path):
            try: os.remove(path)
            except OSError: pass
    finally:
        if proc and proc.poll() is None: proc.kill()
        with lock: active.discard(username)

def check_account(username):
    with lock:
        if username in active: return
    try:
        session=Streamlink()
        session.set_option("http-timeout",20)
        streams=session.streams(f"https://www.tiktok.com/@{username}/live")
        stream=streams.get("best")
        if stream:
            with lock:
                if username in active: return
                active.add(username)
            threading.Thread(target=record_live,args=(username,stream),daemon=True).start()
    except Exception as exc:
        print(f"NOVA LIVE check @{username}:",repr(exc),flush=True)

def loop():
    print("NOVA LIVE watcher started",flush=True)
    while True:
        try:
            cleanup_old_files()
            with db() as c:
                users=[r["username"] for r in c.execute("SELECT username FROM accounts").fetchall()]
            for username in users:
                pool.submit(check_account,username)
        except Exception as exc:
            print("NOVA watcher loop:",repr(exc),flush=True)
        time.sleep(POLL_SECONDS)

def start_watcher():
    threading.Thread(target=loop,daemon=True,name="nova-live-watcher").start()
