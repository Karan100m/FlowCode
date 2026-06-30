"""
FlowCode AI backend regression suite.

Covers:
- Health endpoint
- Demo listings
- C++ execution: Trapping Rainwater (two-pass), O(n^2) brute force,
  infinite-loop timeout fallback, broken compilation, templated/complex code
- Python execution: bubble sort + demo lookup
- Auth gating (401) for /api/auth/me + all /api/projects[/{id}] verbs
- /api/explain Claude streaming
"""
from __future__ import annotations
import os
import time
import json
import pytest
import requests

BASE_URL = os.environ["REACT_APP_BACKEND_URL"].rstrip("/") if os.environ.get("REACT_APP_BACKEND_URL") else None
if not BASE_URL:
    # Fallback: read frontend .env directly so we test what the user sees
    with open("/app/frontend/.env") as f:
        for line in f:
            if line.startswith("REACT_APP_BACKEND_URL="):
                BASE_URL = line.split("=", 1)[1].strip().rstrip("/")
                break

API = f"{BASE_URL}/api"


@pytest.fixture(scope="module")
def s():
    sess = requests.Session()
    sess.headers.update({"Content-Type": "application/json"})
    return sess


# -------------------- Health & demos --------------------
def test_health_root(s):
    r = s.get(f"{API}/", timeout=10)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data == {"app": "FlowCode AI", "ok": True}


def test_demos_list(s):
    r = s.get(f"{API}/demos", timeout=10)
    assert r.status_code == 200, r.text
    demos = r.json()
    assert isinstance(demos, list) and len(demos) >= 1
    # Demo entries use 'id' (key not present); accept either
    keys = {d.get("id") or d.get("key") for d in demos if isinstance(d, dict)}
    assert any("bubble" in (k or "") for k in keys), f"demo ids: {keys}"


def test_demo_bubble_sort_executes(s):
    # Try common demo keys
    candidates = ["bubble_sort", "bubble_sort_py", "bubble_sort_python"]
    last = None
    for key in candidates:
        r = s.post(f"{API}/execute", json={"demo": key}, timeout=20)
        last = r
        if r.status_code == 200:
            data = r.json()
            if data.get("steps"):
                assert len(data["steps"]) > 1
                return
    pytest.fail(f"No bubble-sort demo key returned a trace. last={last.status_code} {last.text[:200]}")


# -------------------- Python tracer --------------------
def test_python_bubble_sort_trace(s):
    code = (
        "def bubble(a):\n"
        "    n = len(a)\n"
        "    for i in range(n):\n"
        "        for j in range(0, n - i - 1):\n"
        "            if a[j] > a[j + 1]:\n"
        "                a[j], a[j + 1] = a[j + 1], a[j]\n"
        "    return a\n"
        "print(bubble([5,3,8,1,2]))\n"
    )
    r = s.post(f"{API}/execute", json={"language": "python", "code": code}, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data.get("language") == "python"
    assert data.get("error") in (None, ""), data.get("error")
    steps = data.get("steps") or []
    assert len(steps) > 5
    # at least one step should expose variables OR arrays array
    assert any(("variables" in st) or ("arrays" in st) for st in steps)
    # final console should contain the sorted output
    last_console = steps[-1].get("console", "")
    assert "1" in last_console and "8" in last_console


# -------------------- C++ tracer --------------------
TRAPPING_TWO_PASS = r"""
#include <bits/stdc++.h>
using namespace std;
int trap(vector<int>& h) {
    int n = h.size();
    if (n == 0) return 0;
    vector<int> L(n), R(n);
    L[0] = h[0];
    for (int i = 1; i < n; i++) L[i] = max(L[i-1], h[i]);
    R[n-1] = h[n-1];
    for (int i = n-2; i >= 0; i--) R[i] = max(R[i+1], h[i]);
    int ans = 0;
    for (int i = 0; i < n; i++) ans += min(L[i], R[i]) - h[i];
    return ans;
}
int main() {
    vector<int> h = {0,1,0,2,1,0,1,3,2,1,2,1};
    cout << trap(h) << endl;
    return 0;
}
"""

TRAPPING_BRUTE = r"""
#include <bits/stdc++.h>
using namespace std;
int main() {
    vector<int> h = {0,1,0,2,1,0,1,3,2,1,2,1};
    int n = h.size();
    int ans = 0;
    for (int i = 0; i < n; i++) {
        int l = 0, r = 0;
        for (int j = 0; j <= i; j++) l = max(l, h[j]);
        for (int j = i; j < n; j++) r = max(r, h[j]);
        ans += min(l, r) - h[i];
    }
    cout << ans << endl;
    return 0;
}
"""

CPP_TEMPLATE_CODE = r"""
#include <bits/stdc++.h>
using namespace std;
template <typename T>
class Box {
public:
    T v;
    Box(T x): v(x) {}
    T get() { return v; }
};
int main() {
    Box<int> b(7);
    cout << b.get() << endl;
    return 0;
}
"""


def test_cpp_trapping_two_pass(s):
    t0 = time.time()
    r = s.post(f"{API}/execute", json={"language": "cpp", "code": TRAPPING_TWO_PASS}, timeout=30)
    elapsed = time.time() - t0
    assert r.status_code == 200, r.text
    data = r.json()
    assert data.get("language") == "cpp"
    assert data.get("error") in (None, ""), f"err={data.get('error')}"
    assert data.get("truncated") is False
    steps = data.get("steps") or []
    assert len(steps) > 0, "expected non-empty steps array"
    final_console = (steps[-1].get("console") or "").strip()
    assert "6" in final_console, f"expected '6' in final console, got {final_console!r}"
    assert elapsed < 20.0


def test_cpp_trapping_brute_force(s):
    t0 = time.time()
    r = s.post(f"{API}/execute", json={"language": "cpp", "code": TRAPPING_BRUTE}, timeout=30)
    elapsed = time.time() - t0
    assert r.status_code == 200, r.text
    data = r.json()
    assert elapsed < 15.0, f"took {elapsed:.1f}s"
    assert data.get("error") in (None, ""), f"err={data.get('error')}"
    steps = data.get("steps") or []
    assert len(steps) > 0
    final_console = (steps[-1].get("console") or "").strip()
    assert "6" in final_console


def test_cpp_infinite_loop_timeout(s):
    code = "#include <iostream>\nint main(){ while(true){} return 0; }\n"
    t0 = time.time()
    r = s.post(f"{API}/execute", json={"language": "cpp", "code": code}, timeout=30)
    elapsed = time.time() - t0
    assert r.status_code == 200, r.text
    data = r.json()
    # Should NOT hang server > 30s -- in fact tracer uses 6s + 6s retry max ~13s
    assert elapsed < 25.0, f"infinite-loop hung for {elapsed:.1f}s"
    err = (data.get("error") or "").lower()
    assert "timed out" in err, f"expected timed out error, got {err!r}"
    assert data.get("truncated") is True
    assert data.get("steps") == []


def test_cpp_broken_compilation(s):
    code = "int main(){ int x = ; }\n"
    r = s.post(f"{API}/execute", json={"language": "cpp", "code": code}, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    err = (data.get("error") or "")
    assert err, "expected compilation error string"
    assert "compil" in err.lower(), f"expected compilation-error text, got {err!r}"
    assert data.get("steps") == []


def test_cpp_template_fallback(s):
    r = s.post(f"{API}/execute", json={"language": "cpp", "code": CPP_TEMPLATE_CODE}, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data.get("error") in (None, ""), f"err={data.get('error')}"
    steps = data.get("steps") or []
    assert len(steps) >= 1
    # Either instrumented or fell back to vanilla; in either case must show "7"
    last_console = (steps[-1].get("console") or "").strip()
    assert "7" in last_console, f"expected '7' in console, got {last_console!r}"
    # If fell back, instrumented flag should be False
    if data.get("instrumented") is False:
        assert len(steps) == 1


# -------------------- Auth gating --------------------
def test_auth_me_unauthorized(s):
    # Use a fresh session w/o cookies
    r = requests.get(f"{API}/auth/me", timeout=10)
    assert r.status_code == 401, r.text


@pytest.mark.parametrize("method,path,body", [
    ("GET", "/projects", None),
    ("POST", "/projects", {"name": "x", "language": "python", "code": ""}),
    ("GET", "/projects/nonexistent", None),
    ("PATCH", "/projects/nonexistent", {"name": "y"}),
    ("DELETE", "/projects/nonexistent", None),
])
def test_projects_require_auth(method, path, body):
    url = f"{API}{path}"
    r = requests.request(method, url, json=body, timeout=10)
    assert r.status_code == 401, f"{method} {path} -> {r.status_code} {r.text}"


# -------------------- Explain streaming (Claude) --------------------
def test_explain_streams_text(s):
    payload = {
        "language": "python",
        "code": "for i in range(3):\n    print(i)\n",
        "line": 1,
        "line_text": "for i in range(3):",
        "context": None,
    }
    with requests.post(f"{API}/explain", json=payload, timeout=60, stream=True) as r:
        assert r.status_code == 200, r.text
        ctype = r.headers.get("content-type", "")
        assert "text/event-stream" in ctype, f"got content-type {ctype!r}"
        body = b""
        t0 = time.time()
        for chunk in r.iter_content(chunk_size=64):
            if chunk:
                body += chunk
            if len(body) > 80 or (time.time() - t0) > 45:
                break
        text = body.decode("utf-8", errors="ignore")
        assert text.strip(), "explain stream returned empty body"
        # Should not be an error marker
        assert "_Error:" not in text or len(text) > 100, f"explain errored quickly: {text[:200]}"
