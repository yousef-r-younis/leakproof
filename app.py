"""LeakProof demo app: four screens (Studio, Tester, Investigate, Judge) on http://localhost:8000.

Run:  python app.py      (needs: pip install cryptography)

For the demo every party runs in this one process, but each keeps its own folder:
data/studio (studio secrets), data/testers/<id> (tester secrets), data/public (shared).
Studio code never reads a tester folder. In a real deployment each tester runs the tester
app on their own machine.
"""

from __future__ import annotations

import json
import secrets
import sys
import traceback
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from leakproof import scene as scene_mod
from leakproof.common import fingerprint
from leakproof.judge import check_cheating_evidence, judge
from leakproof.snippets import snippet
from leakproof.store import Store
from leakproof.studio import Studio, StudioError
from leakproof.tester import Tester, TesterError

ROOT = Path(__file__).parent
STATIC = ROOT / "static"
store = Store(ROOT / "data")
studio = Studio(store)
DEMO_TESTERS = [("alice", "Alice (QA Beirut)"), ("bilal", "Bilal (QA Zahle)"), ("carla", "Carla (Press preview)"), ("dani", "Dani (Streamer)")]


def tester(tid: str) -> Tester:
    if tid not in (store.read("public", "testers.json", default={}) or {}):
        raise TesterError("unknown tester")
    return Tester(store, tid)


def scene_status(sid: str) -> dict:
    doc = store.read("public", "scenes", sid, "package.json")
    pkg = doc["package"]
    reg = store.read("public", "testers.json", default={})
    status = {}
    for t in reg:
        st = "invited"
        if store.exists("public", "scenes", sid, "receipts", t + ".json"): st = "receipt sent"
        if store.exists("public", "scenes", sid, "deliveries", t + ".json"): st = "delivered"
        if store.exists("testers", t, "copies", sid + ".svg"): st = "opened"
        if store.exists("testers", t, "evidence", sid + ".json"): st = "delivery FAILED"
        status[t] = st
    receipts = {}
    for f in store.list("public", "scenes", sid, "receipts"):
        r = store.read("public", "scenes", sid, "receipts", f)["receipt"]
        receipts[r["tester_id"]] = [x["v"][:14] + "…" for x in r["vs"][:3]]
    return {"id": sid, "title": pkg["title"], "created": pkg["created"], "hash": doc["package_sha256"],
            "kinds": [sp["kind"] for sp in pkg["spots"]], "labels": [sp["labels"] for sp in pkg["spots"]],
            "testers": status, "receipts": receipts}


def state() -> dict:
    reg = store.read("public", "testers.json", default={}) or {}
    pub = store.read("public", "studio.json")
    return {
        "ready": pub is not None,
        "studio": {"sign_fp": fingerprint(pub["sign_pub"]), "ot_bits": int(pub["ot"]["n"]).bit_length(),
                   "ot_e_bits": int(pub["ot"]["e"]).bit_length()} if pub else None,
        "testers": [{"id": t, "name": v["name"], "sign_fp": fingerprint(v["sign_pub"]), "enc_fp": fingerprint(v["enc_pub"])} for t, v in reg.items()],
        "scenes": [scene_status(s) for s in store.list("public", "scenes")],
        "leaks": store.read("public", "leaks.json", default=[]) or [],
    }


def new_leak(sid: str, svg: str, truth: str) -> dict:
    leaks = store.read("public", "leaks.json", default=[]) or []
    lid = secrets.token_hex(4)
    leak = {"id": lid, "scene": sid, "label": f"Leak {len(leaks) + 1}: photo found online"}
    store.write_text(svg, "public", "leaks", lid + ".svg")
    leaks.append(leak)
    store.write(leaks, "public", "leaks.json")
    truth_map = store.read("demo", "truth.json", default={}) or {}
    truth_map[lid] = truth                      # demo only: who really made it, shown after the verdict
    store.write(truth_map, "demo", "truth.json")
    return leak


def pick_cover(sid: str, n_hidden: int, n_assigned: int) -> set[int]:
    pkg = store.read("public", "scenes", sid, "package.json")["package"]
    r = secrets.SystemRandom()
    hid = [sp["spot"] for sp in pkg["spots"] if sp["kind"] == "hidden"]
    asg = [sp["spot"] for sp in pkg["spots"] if sp["kind"] == "assigned"]
    return set(r.sample(hid, min(n_hidden, 16)) + r.sample(asg, min(n_assigned, 16)))


# ------------------------------------------------------------------ API
def api(path: str, body: dict, q: dict):
    if path == "/api/state":
        return state()
    if path == "/api/art":   # drawings for the Before / After simulation
        return {"spots": scene_mod.CATALOGUE[:16]}
    if path == "/api/code":  # source code shown in the Crypto tab
        return {"snippets": snippet(q["page"])}
    if path == "/api/setup":
        store.reset()
        studio.setup()
        for tid, name in DEMO_TESTERS:
            Tester(store, tid).register(name)
        sid = studio.create_scene("Chapter 7: The Lighthouse")
        return {"scene": sid}
    if path == "/api/scene":
        return {"scene": studio.create_scene(body.get("title") or "Untitled scene", cheat_identical_spot=0 if body.get("cheat_identical") else None)}
    if path == "/api/tester/register":
        tid = body["id"].strip().lower()
        if not tid.isalnum():
            raise TesterError("tester ID: letters and digits only")
        Tester(store, tid).register(body.get("name") or tid)
        return {"ok": True}
    if path == "/api/tester/request":
        t = tester(body["tester"])
        r = t.request(body["scene"])
        doc = store.read("public", "scenes", body["scene"], "package.json")
        picks = ["AB"[ch.b] for _, ch in t.choices(doc)]
        return {"vs": [x["v"][:20] + "…" for x in r["receipt"]["vs"]], "picks_local_only": picks}
    if path == "/api/studio/deliver":
        studio.deliver(body["scene"], body["tester"], cheat_spot=secrets.randbelow(16) if body.get("sabotage") else None)
        return {"ok": True}
    if path == "/api/tester/open":
        return tester(body["tester"]).open(body["scene"])
    if path == "/api/tester/copy":
        return {"svg": store.read_text("testers", q["tester"], "copies", q["scene"] + ".svg")}
    if path == "/api/tester/leak":
        t = tester(body["tester"])
        svg = t.leak_photo(body["scene"], pick_cover(body["scene"], int(body.get("hide_hidden", 3)), int(body.get("hide_assigned", 3))))
        return new_leak(body["scene"], svg, f"{body['tester']} (honest leak by the tester)")
    if path == "/api/studio/frame":
        svg = studio.fabricate_leak(body["scene"], body["accused"], pick_cover(body["scene"], int(body.get("hide_hidden", 3)), int(body.get("hide_assigned", 3))))
        return new_leak(body["scene"], svg, f"the STUDIO, trying to frame {body['accused']}")
    if path == "/api/leak":
        leak = next(l for l in store.read("public", "leaks.json") if l["id"] == q["id"])
        return {**leak, "svg": store.read_text("public", "leaks", q["id"] + ".svg")}
    if path == "/api/investigate":
        leak = next(l for l in store.read("public", "leaks.json") if l["id"] == body["leak"])
        svg = store.read_text("public", "leaks", leak["id"] + ".svg")
        clues = body.get("clues")
        clues = {int(k): int(v) for k, v in clues.items()} if clues else studio.read_clues(leak["scene"], svg)
        res = studio.investigate(leak["scene"], clues)
        return {**res, "clues": {str(k): v for k, v in clues.items()}, "scene": leak["scene"]}
    if path == "/api/judge":
        leak = next(l for l in store.read("public", "leaks.json") if l["id"] == body["leak"])
        clues = {int(k): int(v) for k, v in body["clues"].items()}
        accused = body["accused"]
        opening = None if body.get("refuse") else tester(accused).opening(leak["scene"])
        out = judge(store, leak["scene"], accused, clues, studio.reveal_for_judge(leak["scene"], accused), opening)
        out["truth"] = (store.read("demo", "truth.json", default={}) or {}).get(leak["id"])
        return out
    if path == "/api/evidence":
        t = tester(body["tester"])
        ev = t.evidence(body["scene"])
        if not ev:
            return {"studio_cheated": False, "reason": "this tester has no failed delivery for that scene"}
        return check_cheating_evidence(store, body["scene"], body["tester"], ev, t.opening(body["scene"]))
    raise KeyError(path)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:")
        self.end_headers()
        self.wfile.write(body)

    def _handle(self, body):
        u = urlparse(self.path)
        if u.path.startswith("/api/"):
            try:
                out = api(u.path, body, {k: v[0] for k, v in parse_qs(u.query).items()})
                self._send(200, json.dumps(out).encode(), "application/json")
            except (StudioError, TesterError, ValueError, KeyError, StopIteration, FileNotFoundError) as e:
                self._send(400, json.dumps({"error": str(e) or e.__class__.__name__}).encode(), "application/json")
            except Exception as e:
                traceback.print_exc()
                self._send(500, json.dumps({"error": f"{e.__class__.__name__}: {e}"}).encode(), "application/json")
            return
        name = "index.html" if u.path in ("/", "") else u.path.lstrip("/")
        f = (STATIC / name).resolve()
        if STATIC.resolve() not in f.parents or not f.is_file():
            return self._send(404, b"not found", "text/plain")
        ctype = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".mp4": "video/mp4"}.get(f.suffix, "application/octet-stream")
        self._send(200, f.read_bytes(), ctype)

    def do_GET(self):
        self._handle({})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        self._handle(json.loads(self.rfile.read(n) or b"{}"))


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"LeakProof running at http://localhost:{port}")
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
