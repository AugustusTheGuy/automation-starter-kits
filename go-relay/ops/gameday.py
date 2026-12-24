#!/usr/bin/env python3
"""Break the lab on purpose while traffic runs, and measure what senders notice.

    ./gameday.py list
    ./gameday.py run pod-kill node-loss     # or: run all
    ./gameday.py report                     # rebuild results/README.md from the JSON files

Each drill sends signed events at a fixed rate, breaks something 15 seconds in, and records failed
requests, time to recovery, lost and duplicated events, and which alerts fired and when.
Uses only the Python standard library, kubectl, helm and (for node-loss) docker.

It drives the local lab. cloud-deploy/aws-eks/scripts/gameday.sh points it at EKS instead, through
GAMEDAY_VALUES, GAMEDAY_RESULTS, LOADGEN_IMAGE and EKS_DATABASE.
"""
import json, os, re, subprocess, sys, threading, time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = Path(os.environ.get("GAMEDAY_RESULTS", HERE / "results"))
VALUES = os.environ.get("GAMEDAY_VALUES", str(HERE / "lab/values.yaml"))
LOADGEN = os.environ.get("LOADGEN_IMAGE", "loadgen:lab")
EKS_DATABASE = os.environ.get("EKS_DATABASE")  # set only on EKS
CHART = HERE.parent / "deploy/helm/go-relay"
INJECT_AT = 15  # seconds of normal traffic before the fault
APP = "app.kubernetes.io/name=go-relay"


def sh(*cmd, check=True, stdin=None):
    p = subprocess.run(cmd, capture_output=True, text=True, input=stdin)
    if check and p.returncode:
        sys.exit(f"{' '.join(cmd)}\n{p.stderr}")
    return p.stdout.strip()


def k(*a, **kw):
    return sh("kubectl", *a, **kw)


def helm(*extra, check=True):
    return subprocess.run(["helm", "upgrade", "--install", "demo", str(CHART), "-n", "relay", "-f",
                           VALUES, "--wait", *extra], capture_output=True, text=True, check=check)


def pods():
    items = json.loads(k("-n", "relay", "get", "pods", "-l", APP, "-o", "json"))["items"]
    return [{"name": p["metadata"]["name"], "node": p["spec"].get("nodeName"),
             "ready": any(c["type"] == "Ready" and c["status"] == "True" for c in p["status"].get("conditions", []))
             and "deletionTimestamp" not in p["metadata"],
             "restarts": sum(c["restartCount"] for c in p["status"].get("containerStatuses", []))} for p in items]


def prom(path):
    return json.loads(k("get", "--raw", f"/api/v1/namespaces/ops/services/prometheus:9090/proxy/api/v1/{path}"))["data"]


def firing():
    return {a["labels"]["alertname"] for a in prom("alerts")["alerts"] if a["state"] == "firing"}


def loadgen_pod(name, args):
    return json.dumps({"apiVersion": "v1", "kind": "Pod", "metadata": {"name": name, "namespace": "ops", "labels": {"app": "loadgen"}},
        "spec": {"restartPolicy": "Never", "nodeSelector": {"role": "ops"}, "containers": [{
            "name": "loadgen", "image": LOADGEN, "imagePullPolicy": "IfNotPresent", "args": args,
            "envFrom": [{"secretRef": {"name": "relay-auth"}}]}]}})


# ---- drills: each breaks something, and returns a function that puts it back ----

def victim_node():
    """A node with a relay pod that does not also run the monitoring."""
    ops = k("get", "nodes", "-l", "role=ops", "-o", "name")
    return next(p["node"] for p in pods() if f"node/{p['node']}" not in ops.split())


def pod_kill():
    """One relay pod is killed without warning"""
    k("-n", "relay", "delete", "pod", pods()[0]["name"], "--grace-period=0", "--force", "--wait=false")


def node_drain():
    """A node is emptied for maintenance"""
    node = victim_node()
    k("drain", node, "--ignore-daemonsets", "--delete-emptydir-data", "--timeout=60s")
    return lambda: k("uncordon", node)


def node_loss():
    """A node loses power"""
    node = victim_node()
    if EKS_DATABASE:  # the node group starts a new instance by itself
        instance = k("get", "node", node, "-o", "jsonpath={.spec.providerID}").rsplit("/", 1)[1]
        sh("aws", "ec2", "terminate-instances", "--instance-ids", instance)
        return None
    sh("docker", "kill", node)
    return lambda: sh("docker", "start", node)


def bad_release():
    """A release with a wrong setting never becomes ready"""
    p = helm("--set", "env.KILL_FILE=/etc/hostname", "--timeout", "30s", "--rollback-on-failure", check=False)
    if p.returncode == 0:
        sys.exit("the bad release was accepted")


def good_release():
    """A normal release replaces every pod"""
    helm("--set-string", f"podAnnotations.release={int(time.time())}", "--timeout", "90s")


def database_outage():
    """The database is down for 30 seconds"""
    if EKS_DATABASE:  # a reboot; how long it takes is up to RDS
        sh("aws", "rds", "reboot-db-instance", "--db-instance-identifier", EKS_DATABASE)
        return
    k("-n", "ops", "scale", "statefulset/postgres", "--replicas=0")
    time.sleep(30)
    k("-n", "ops", "scale", "statefulset/postgres", "--replicas=1")


def large_bodies():
    """An unsigned sender opens 100 large requests at once"""
    k("-n", "ops", "delete", "pod", "flood", "--ignore-not-found")
    k("apply", "-f", "-", stdin=loadgen_pod("flood", ["flood", "-url", URL, "-clients", "100", "-duration", "20s"]))
    k("-n", "ops", "wait", "--for=jsonpath={.status.phase}=Succeeded", "pod/flood", "--timeout=60s")


def surge():
    """Traffic rises to seven times normal"""
    k("-n", "ops", "delete", "pod", "surge", "--ignore-not-found")
    k("apply", "-f", "-", stdin=loadgen_pod("surge", ["send", "-url", URL, "-rate", "600", "-duration", "45s", "-run", f"surge{int(time.time())}"]))


URL = "http://demo-go-relay.relay/"
DRILLS = {  # name: (function, seconds of traffic)
    "pod-kill": (pod_kill, 45), "good-release": (good_release, 60), "node-drain": (node_drain, 60),
    "node-loss": (node_loss, 240 if EKS_DATABASE else 105), "bad-release": (bad_release, 75), "large-bodies": (large_bodies, 60),
    "surge": (surge, 75), "database-outage": (database_outage, 75),
}


def steady():
    """Wait until exactly the minimum number of pods is ready, monitoring sees all of them, and no
    alert is firing. A drill that starts with an alert on cannot show whether the fault raises it."""
    state = None
    for _ in range(300):
        ps = pods()
        seen = sum(t["health"] == "up" for t in prom("targets?state=active")["activeTargets"] if t["labels"]["job"] == "relay")
        state = {"pods": len(ps), "ready": sum(p["ready"] for p in ps), "scraped": seen, "firing": sorted(firing())}
        if state == {"pods": 3, "ready": 3, "scraped": 3, "firing": []}:
            return
        time.sleep(2)
    sys.exit(f"the lab did not settle: {state}")


def run(name, rate=100):
    fault, seconds = DRILLS[name]
    steady()
    before, restarts = pods(), sum(p["restarts"] for p in pods())
    job, run_id = f"load-{name}", f"{name}-{int(time.time())}"
    k("-n", "ops", "delete", "pod", job, "--ignore-not-found")
    k("apply", "-f", "-", stdin=loadgen_pod(job, ["send", "-url", URL, "-sink", "http://sink.ops/", "-rate", str(rate),
                                                  "-duration", f"{seconds}s", "-run", run_id]))
    k("-n", "ops", "wait", "--for=condition=Ready", f"pod/{job}", "--timeout=30s")
    time.sleep(INJECT_AT)
    injected, restore, broken, seen, low, most = time.time(), [], [], {}, None, 0

    def inject():
        try:
            restore.append(fault())
        except BaseException as e:  # including sys.exit from sh()
            broken.append(getattr(e, "stderr", None) or e)

    t = threading.Thread(target=inject)
    t.start()
    ready_again = None
    while True:
        now = time.time() - injected
        try:
            ps, alerts = pods(), firing()
        except SystemExit:
            continue
        ready = sum(p["ready"] for p in ps)
        most = max(most, ready)
        if ready < min(3, len(before)):
            low, ready_again = min(ready, low if low is not None else 99), None
        elif low is not None and ready_again is None:
            ready_again = round(now, 1)
        for a in alerts:
            seen.setdefault(a, round(now, 1))
        if k("-n", "ops", "get", "pod", job, "-o", "jsonpath={.status.phase}") in ("Succeeded", "Failed"):
            break
        time.sleep(0.5)
    t.join()
    if broken:  # nothing was tested, so record nothing
        sys.exit(f"{name}: the fault itself failed: {broken[0]}")
    r = json.loads(k("-n", "ops", "logs", job).splitlines()[-1])
    offset = injected - datetime.fromisoformat(re.sub(r"(\.\d{6})\d*", r"\1", r["start"]).replace("Z", "+00:00")).timestamp()
    bad = [s["t"] for s in r["per_second"] if s["failed"] and s["t"] + 1 > offset]
    early = sum(s["failed"] for s in r["per_second"] if s["t"] + 1 <= offset)
    out = {"drill": name, "what": fault.__doc__, "date": time.strftime("%Y-%m-%d"), "rate_per_second": rate,
           "injected_at_s": round(offset, 1), "failed_before_fault": early,
           "last_failure_after_s": round(max(bad) + 1 - offset, 1) if bad else 0,
           "seconds_with_failures": len(bad), "lowest_ready_pods": low if low is not None else 3, "most_ready_pods": most,
           "ready_pods_restored_after_s": ready_again,
           "restarts": max(0, sum(p["restarts"] for p in pods()) - restarts),
           "alerts_after_s": dict(sorted(seen.items(), key=lambda kv: kv[1])), "traffic": r}
    if name == "database-outage" and not EKS_DATABASE:
        out["fault_lasted_s"] = 30
    for f in restore:
        if f:
            f()
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / f"{name}.json").write_text(json.dumps(out, indent=1) + "\n")
    line(out)
    return out


def line(o):
    t = o["traffic"]
    print(f"{o['drill']:16} {t['events']} events, {t['failed_requests']} of {t['requests']} requests failed, last failure "
          f"{o['last_failure_after_s']} s after the fault, lost {t['events_lost']}, given up {t['events_given_up']}, duplicated "
          f"{t['events_duplicated']}, p95 {t['latency_ms']['p95']} ms, alerts {o['alerts_after_s']}", flush=True)


def report():
    rows = [json.loads(p.read_text()) for p in sorted(RESULTS.glob("*.json"))]
    order = list(DRILLS)
    rows.sort(key=lambda r: order.index(r["drill"]))
    md = ["# Failure drill results", "", "Written by `gameday.py report` from the JSON files here. Do not edit by hand.", "",
          "| Drill | Events | Failed requests | Last failure after | Events lost | Delivered twice | p95 | First alert |",
          "|---|---|---|---|---|---|---|---|"]
    for o in rows:
        t = o["traffic"]
        first = next(iter(o["alerts_after_s"].items()), None)
        md.append(f"| {o['what']} (`{o['drill']}`) | {t['events']:,} | {t['failed_requests']:,} of {t['requests']:,} | "
                  f"{o['last_failure_after_s'] or '-'}{' s' if o['last_failure_after_s'] else ''} | {t['events_lost'] + t['events_given_up']} | "
                  f"{t['events_duplicated']} | {t['latency_ms']['p95']:.0f} ms | {f'{first[0]}, {first[1]} s' if first else 'none'} |")
    (RESULTS / "README.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["list"]:
        for n, (f, _) in DRILLS.items():
            print(f"{n:16} {f.__doc__}")
    elif a[:1] == ["report"]:
        report()
    elif a[:1] == ["run"] and a[1:]:
        for n in (DRILLS if a[1:] == ["all"] else a[1:]):
            run(n)
        report()
    else:
        sys.exit(__doc__)
