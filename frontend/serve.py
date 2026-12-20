"""WarmMeal single-PC server. Bind only to loopback."""
import urllib.parse, urllib.request
import hashlib, hmac, json, os, re, secrets, sqlite3, time, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from contextlib import closing

ROOT = Path(__file__).resolve().parent
DATA = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "WarmMealLocal"
DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
DB = DATA / "accounts.sqlite3"
with closing(sqlite3.connect(DB)) as db:
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY, salt BLOB, digest BLOB,
        plans TEXT DEFAULT '[]', places TEXT DEFAULT '[]');
    CREATE TABLE IF NOT EXISTS sessions(key BLOB PRIMARY KEY, name TEXT, expiry REAL);
    """)
lock = threading.Lock()
attempts = []

class Site(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kw):
        super().__init__(*args,directory=str(ROOT/"dist"),**kw)

    def end_headers(self):
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Cache-Control","no-store")
        super().end_headers()

    def respond(self,code,data):
        raw=json.dumps({"error":data} if isinstance(data,str) else data).encode()
        self.send_response(code)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        if (self.headers.get("Host")!="127.0.0.1:5173" or
            self.headers.get("Origin")!="http://127.0.0.1:5173" or
            self.headers.get_content_type()!="application/json"):
            return self.respond(403,"Open http://127.0.0.1:5173")
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=600000: raise ValueError
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict): raise ValueError
            if self.path=="/search":
                q=str(data.get("q","")).strip()
                if not 3<=len(q)<=180: raise ValueError
                url="https://photon.komoot.io/api/?q="+urllib.parse.quote(q,safe="")+"&countrycode=IN&limit=3"
                req=urllib.request.Request(url,headers={"User-Agent":"WarmMeal-Local/1.0"})
                try:
                    with urllib.request.urlopen(req,timeout=10) as response:
                        result=json.loads(response.read(250000))
                    return self.respond(200,{"features":result["features"][:3]})
                except (OSError,ValueError,KeyError,TypeError):
                    return self.respond(503,"Search unavailable.")
            with lock,closing(sqlite3.connect(DB)) as db,db:
                code,result=self.account(db,data)
            self.respond(code,result)
        except (ValueError,TypeError,RecursionError):
            self.respond(400,"Check your input.")
        except sqlite3.Error:
            self.respond(503,"Local storage unavailable.")

    def account(self,db,data):
        action=self.path
        token=self.headers.get("Authorization","").removeprefix("Bearer ")
        key=hashlib.sha256(token.encode()).digest()
        now=time.time()
        db.execute("DELETE FROM sessions WHERE expiry<=?",(now,))
        if action in ("/account/register","/account/login"):
            attempts[:]=[a for a in attempts if a>now-60]
            if len(attempts)>=12: return 429,"Wait one minute before trying again."
            name=str(data.get("name","")).strip().lower()
            password=data.get("password")
            if not re.fullmatch(r'[a-z0-9_.-]{3,32}',name) or not isinstance(password,str) or not 10<=len(password)<=128:
                return 400,"Use a 3–32 character username and a 10–128 character password."
            attempts.append(now)
            row=db.execute("SELECT salt,digest FROM users WHERE name=?",(name,)).fetchone()
            salt=row[0] if row else secrets.token_bytes(16)
            digest=hashlib.scrypt(password.encode(),salt=salt,n=2**15,r=8,p=3,maxmem=67108864)
            if action.endswith("register"):
                if row: return 409,"Username already taken on this laptop."
                db.execute("INSERT INTO users(name,salt,digest) VALUES(?,?,?)",(name,salt,digest))
            elif not row or not hmac.compare_digest(row[1],digest):
                return 401,"Incorrect username or password."
            token=secrets.token_urlsafe(32)
            key=hashlib.sha256(token.encode()).digest()
            db.execute("INSERT INTO sessions VALUES(?,?,?)",(key,name,now+28800))
        if action=="/account/logout":
            db.execute("DELETE FROM sessions WHERE key=?",(key,))
            return 200,{}
        row=db.execute("SELECT name FROM sessions WHERE key=?",(key,)).fetchone()
        if not row: return 401,"Please sign in again."
        name=row[0]
        if action in ("/account/plans","/account/places"):
            field=action.split("/")[-1]
            value=data.get("value")
            if not isinstance(value,list) or len(value)>(12 if field=="plans" else 40) or not all(isinstance(v,dict) for v in value):
                return 400,"Invalid saved items."
            db.execute("UPDATE users SET "+field+"=? WHERE name=?",(json.dumps(value),name))
            return 200,{}
        if action not in ("/account/register","/account/login","/account/me"):return 404,"Unknown action."
        plans,places=db.execute("SELECT plans,places FROM users WHERE name=?",(name,)).fetchone()
        return 200,dict(name=name,token=token,plans=json.loads(plans),places=json.loads(places))

if __name__=="__main__":
    print("Open http://127.0.0.1:5173",flush=True)
    ThreadingHTTPServer(("127.0.0.1",5173),Site).serve_forever()
