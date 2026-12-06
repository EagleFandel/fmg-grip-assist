#!/usr/bin/env python3
"""On-board smoke tests for the grasp stack. Run on the RDK: python3 smoke_test.py"""
import json
import time
import urllib.request


def call(port, path, body=None, timeout=3, method=None):
    url = f'http://127.0.0.1:{port}{path}'
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        url, data=data, headers={'Content-Type': 'application/json'},
        method=method)
    t0 = time.time()
    r = urllib.request.urlopen(req, timeout=timeout)
    dt = time.time() - t0
    raw = r.read()
    return r.status, dict(r.headers), (json.loads(raw) if raw else {}), dt


ok = fail = 0


def check(name, cond, detail=''):
    global ok, fail
    tag = 'PASS' if cond else 'FAIL'
    if cond:
        ok += 1
    else:
        fail += 1
    print(f'[{tag}] {name} {detail}', flush=True)


# T2: CORS preflight on the intent endpoint
st, hdr, _, _ = call(8082, '/api/intent', method='OPTIONS')
check('T2 OPTIONS preflight', st == 204 and
      hdr.get('Access-Control-Allow-Origin') == '*', f'status={st}')

# T3: pneumatic macros while the bridge probes USB ports every 3s
for a in ('grip', 'hold', 'release', 'estop'):
    try:
        st, _, r, dt = call(8080, '/api/macro', {'action': a})
        check(f'T3 pneumatic {a}', r.get('ok') is True, f'{dt:.2f}s')
    except Exception as e:
        check(f'T3 pneumatic {a}', False, repr(e))
    time.sleep(1)

# T4: intent spam x10 -> no wedge, bridge stays responsive
t0 = time.time()
results = []
for i in range(10):
    try:
        _, _, r, _ = call(8082, '/api/intent', {'cmd': 'grip' if i % 2 == 0 else 'release'})
        results.append(r.get('ok'))
    except Exception as e:
        results.append(repr(e))
spam_dt = time.time() - t0
check('T4 intent spam x10', all(r is True for r in results),
      f'{spam_dt:.1f}s total')
_, _, r, _ = call(8082, '/api/status', timeout=3)
check('T4 bridge responsive after spam', r.get('ok') is True,
      f"fps={r.get('fps')} lost={r.get('lost')} bad={r.get('bad')}")

# T6: servo offline -> fast clean error, no wedging
try:
    st, _, r, dt = call(8081, '/api/macro', {'action': 'grip'})
    check('T6 servo error path', dt < 3, f'{dt:.2f}s result={r}')
except Exception as e:
    check('T6 servo error path', False, repr(e))

# T7: panel aggregation
_, _, r, _ = call(8083, '/api/status')
check('T7 panel aggregates 3 services',
      all(r.get(k) is not None for k in ('fmg', 'servo', 'pneu')))

# T8: link quality snapshot
_, _, r, _ = call(8082, '/api/status')
check('T8 FMG link up', r.get('source') in ('usb', 'ble'),
      f"source={r.get('source')} fps={r.get('fps')} lost={r.get('lost')} bad={r.get('bad')}")

print(f'\n{ok} passed, {fail} failed', flush=True)
