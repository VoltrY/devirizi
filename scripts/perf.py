"""6 eşzamanlı oturumda kullanıcı başına 50 API işlemi yapar ve yanıt sürelerini ölçer.

Kullanım (demo verisiyle çalışan yığına karşı): python3 scripts/perf.py [http://127.0.0.1:3000]
Yalnız standart kütüphane kullanır. Sonuçlar: istek sayısı, hata sayısı, medyan, p95, en yüksek.
"""

import http.cookiejar
import json
import statistics
import sys
import threading
import time
import urllib.error
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:3000"
USERS = ["deniz", "ece", "mert", "selin", "can", "ada"]
OPS_PER_USER = 50

durations: list[float] = []
errors: list[str] = []
lock = threading.Lock()


def session(name: str, barrier: threading.Barrier) -> None:
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

    def call(method: str, path: str, body: dict | None = None, timed: bool = True):
        headers = {"origin": BASE}
        csrf = next((c.value for c in jar if c.name == "devirizi_csrf"), None)
        if csrf:
            headers["x-csrf-token"] = csrf
        data = None
        if body is not None:
            headers["content-type"] = "application/json"
            data = json.dumps(body).encode()
        req = urllib.request.Request(BASE + "/api" + path, data=data, method=method, headers=headers)
        start = time.perf_counter()
        try:
            with opener.open(req, timeout=30) as resp:
                payload = resp.read()
                status = resp.status
        except urllib.error.HTTPError as e:
            payload, status = e.read(), e.code
        elapsed = time.perf_counter() - start
        with lock:
            if timed:
                durations.append(elapsed)
            if status >= 400:
                errors.append(f"{name} {method} {path} -> {status}")
        return json.loads(payload) if payload else None

    call("POST", "/auth/login", {"email": f"{name}@kuzeyhan.example", "password": "Demo1234!"}, timed=False)
    assets = call("GET", "/assets", timed=False)["items"]
    handovers = call("GET", "/handovers", timed=False)
    projects = call("GET", "/projects", timed=False)
    barrier.wait()
    for i in range(OPS_PER_USER):
        step = i % 10
        if step == 0:
            call("GET", "/dashboard")
        elif step == 1:
            call("GET", "/assets?q=hesap")
        elif step == 2 and assets:
            call("GET", f"/assets/{assets[i % len(assets)]['id']}")
        elif step == 3:
            call("GET", "/handovers")
        elif step == 4 and handovers:
            call("GET", f"/handovers/{handovers[i % len(handovers)]['id']}")
        elif step == 5:
            call("GET", "/notifications")
        elif step == 6 and projects:
            call("GET", f"/projects/{projects[i % len(projects)]['id']}")
        elif step == 7:
            call("GET", "/auth/me")
        elif step == 8 and name in ("deniz", "ada") and projects:
            call("POST", f"/projects/{projects[0]['id']}/entries", {"kind": "decision", "title": f"Yük testi notu {name} {i}"})
        elif step == 8 or step == 9:
            call("GET", "/members")
        else:
            call("GET", "/dashboard")


def main() -> int:
    barrier = threading.Barrier(len(USERS))
    threads = [threading.Thread(target=session, args=(u, barrier)) for u in USERS]
    start = time.perf_counter()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    total = time.perf_counter() - start
    ordered = sorted(durations)
    p95 = ordered[max(0, int(len(ordered) * 0.95) - 1)]
    print(f"Oturum: {len(USERS)}, ölçülen istek: {len(ordered)}, hata: {len(errors)}, toplam süre: {total:.2f} sn")
    print(f"Medyan: {statistics.median(ordered) * 1000:.0f} ms, p95: {p95 * 1000:.0f} ms, en yüksek: {ordered[-1] * 1000:.0f} ms")
    for e in errors[:10]:
        print("  " + e)
    ok = not errors and p95 < 2.0
    print("Sonuç: " + ("GEÇTİ (p95 < 2 sn, hata yok)" if ok else "KALDI"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
