import os, sqlite3, secrets
from datetime import datetime, timezone
from contextlib import closing
from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel, Field
import httpx
from watcher import start_watcher, RECORDINGS_DIR

DB_PATH=os.getenv("DB_PATH","/tmp/nova_live.db")
ADMIN_PASSWORD=os.getenv("ADMIN_PASSWORD","")
EVENT_SECRET=os.getenv("EVENT_SECRET","")
BOT_TOKEN=os.getenv("TELEGRAM_BOT_TOKEN","")
CHAT_ID=os.getenv("TELEGRAM_CHAT_ID","")
app=FastAPI(title="NOVA LIVE")

def db():
    c=sqlite3.connect(DB_PATH, timeout=20); c.row_factory=sqlite3.Row; return c

def init():
    os.makedirs(os.path.dirname(DB_PATH) or ".",exist_ok=True)
    os.makedirs(RECORDINGS_DIR,exist_ok=True)
    with closing(db()) as c:
        c.execute("CREATE TABLE IF NOT EXISTS accounts(id INTEGER PRIMARY KEY,username TEXT UNIQUE,created_at TEXT,last_status TEXT DEFAULT 'unknown',last_event TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,username TEXT,event_type TEXT,title TEXT,occurred_at TEXT)")
        c.commit()

@app.on_event("startup")
def startup():
    init()
    start_watcher()

def admin(authorization:str|None=Header(default=None)):
    if not ADMIN_PASSWORD: raise HTTPException(503,"ADMIN_PASSWORD ayarlanmamış")
    if not authorization or not secrets.compare_digest(authorization,"Bearer "+ADMIN_PASSWORD):
        raise HTTPException(401,"Panel parolası hatalı")
    return True

class Account(BaseModel):
    username:str=Field(min_length=2,max_length=24,pattern=r"^[A-Za-z0-9._@]+$")

class Event(BaseModel):
    username:str
    event:str=Field(pattern="^(live_started|live_ended)$")
    title:str|None=None
    occurred_at:str|None=None

@app.get("/",response_class=HTMLResponse)
def home():
    return open("app/index.html",encoding="utf-8").read()

@app.get("/health")
def health():
    return {"ok":True,"service":"nova-live","time":datetime.now(timezone.utc).isoformat()}

@app.get("/api/accounts")
def accounts(_:bool=Depends(admin)):
    with closing(db()) as c:
        return [dict(x) for x in c.execute("SELECT * FROM accounts ORDER BY id DESC")]

@app.post("/api/accounts")
def add(a:Account,_:bool=Depends(admin)):
    u=a.username.lower().lstrip("@")
    with closing(db()) as c:
        if c.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]>=10:
            raise HTTPException(400,"En fazla 10 hesap")
        try:
            c.execute("INSERT INTO accounts(username,created_at) VALUES(?,?)",
                      (u,datetime.now(timezone.utc).isoformat())); c.commit()
        except sqlite3.IntegrityError:
            raise HTTPException(409,"Hesap zaten ekli")
    return {"ok":True,"username":u}

@app.delete("/api/accounts/{username}")
def remove(username:str,_:bool=Depends(admin)):
    with closing(db()) as c:
        c.execute("DELETE FROM accounts WHERE username=?",(username.lower().lstrip("@"),)); c.commit()
    return {"ok":True}

@app.get("/api/events")
def events(_:bool=Depends(admin)):
    with closing(db()) as c:
        return [dict(x) for x in c.execute("SELECT * FROM events ORDER BY id DESC LIMIT 100")]

@app.get("/api/recordings")
def recordings(_:bool=Depends(admin)):
    os.makedirs(RECORDINGS_DIR,exist_ok=True)
    rows=[]
    for name in sorted(os.listdir(RECORDINGS_DIR),reverse=True):
        path=os.path.join(RECORDINGS_DIR,name)
        if os.path.isfile(path) and name.lower().endswith(".mp4"):
            rows.append({"name":name,"size":os.path.getsize(path),"url":"/api/recordings/"+name})
    return rows

@app.get("/api/recordings/{filename}")
def recording_file(filename:str,_:bool=Depends(admin)):
    if os.path.basename(filename)!=filename or not filename.lower().endswith(".mp4"):
        raise HTTPException(400,"Geçersiz dosya")
    path=os.path.join(RECORDINGS_DIR,filename)
    if not os.path.isfile(path): raise HTTPException(404,"Kayıt bulunamadı")
    return FileResponse(path,media_type="video/mp4",filename=filename)

async def notify(msg):
    if not BOT_TOKEN or not CHAT_ID: return False
    async with httpx.AsyncClient(timeout=15) as client:
        r=await client.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                            json={"chat_id":CHAT_ID,"text":msg})
        r.raise_for_status()
    return True

@app.post("/api/test-notification")
async def test(_:bool=Depends(admin)):
    if not await notify("✅ NOVA LIVE test bildirimi"):
        raise HTTPException(503,"Telegram token/chat ID eksik")
    return {"ok":True}

@app.post("/api/events")
async def event(e:Event,x_nova_secret:str|None=Header(default=None)):
    if not EVENT_SECRET or not x_nova_secret or not secrets.compare_digest(EVENT_SECRET,x_nova_secret):
        raise HTTPException(401,"Olay anahtarı hatalı")
    u=e.username.lower().lstrip("@")
    stamp=e.occurred_at or datetime.now(timezone.utc).isoformat()
    with closing(db()) as c:
        if not c.execute("SELECT 1 FROM accounts WHERE username=?",(u,)).fetchone():
            raise HTTPException(404,"Hesap takip listesinde yok")
        c.execute("INSERT INTO events(username,event_type,title,occurred_at) VALUES(?,?,?,?)",
                  (u,e.event,e.title,stamp))
        c.execute("UPDATE accounts SET last_status=?,last_event=? WHERE username=?",
                  ("live" if e.event=="live_started" else "offline",stamp,u)); c.commit()
    label="CANLI YAYIN BAŞLADI" if e.event=="live_started" else "CANLI YAYIN BİTTİ"
    sent=await notify(f"🔴 NOVA LIVE\n@{u}: {label}"+(f"\n{e.title}" if e.title else ""))
    return {"ok":True,"telegram_sent":sent}
