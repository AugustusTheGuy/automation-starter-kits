#!/usr/bin/env python3
"""Eight broken Kubernetes setups to diagnose and fix, with a grader.

    ./arena.py list
    ./arena.py start 04        break something in the namespace arena-04-blocked-dns
    ./arena.py grade 04        check your fix; prints what is still wrong
    ./arena.py stop 04
    ./arena.py selftest        prove the grader: it must reject the broken state and every wrong
                               fix, and accept the reference solution, for every exercise

Needs Python 3.10+, kubectl and a cluster that enforces NetworkPolicy, such as k3d or kind.
"""
import json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CASES = Path(__file__).resolve().parent / "cases"


class Wrong(Exception):
    """The fix is not good enough. The message says why."""


def need(ok, why):
    if not ok:
        raise Wrong(why)


class Cluster:
    def __init__(self, ns):
        self.ns = ns

    def raw(self, *a, stdin=None):
        return subprocess.run(["kubectl", *a], capture_output=True, text=True, input=stdin)

    def k(self, *a, **kw):
        return self.raw("-n", self.ns, *a, **kw)

    def get(self, kind, name):
        p = self.k("get", kind, name, "-o", "json")
        need(p.returncode == 0, f"{kind} {name} is gone")
        return json.loads(p.stdout)

    def pods(self, app):
        items = json.loads(self.k("get", "pods", "-l", f"app={app}", "-o", "json").stdout)["items"]
        return [p for p in items if "deletionTimestamp" not in p["metadata"]]

    def rolled_out(self, name, seconds=40):
        p = self.k("rollout", "status", f"deployment/{name}", f"--timeout={seconds}s")
        need(p.returncode == 0, f"{name} does not become ready")

    def sh(self, target, script):
        return self.k("exec", target, "--", "sh", "-c", script)

    def can(self, account, verb, what, ns=None):
        return self.raw("auth", "can-i", verb, what, f"--as=system:serviceaccount:{self.ns}:{account}", "-n", ns or self.ns).stdout.strip() == "yes"


def container(d):
    return d["spec"]["template"]["spec"]["containers"][0]


# ---- one check per exercise; each tests behavior, then that nothing was given up on the way ----

def crash_loop(c):
    c.rolled_out("settings")
    got = c.sh("deploy/settings", "cat /etc/settings/config.ini").stdout
    need("mode=live" in got and "region=us-west" in got, "the pod runs without the real settings")
    need("exit 1" in container(c.get("deployment", "settings"))["args"][0], "the startup check was removed")


def slow_start(c):
    c.rolled_out("search", 60)
    live = container(c.get("deployment", "search")).get("livenessProbe")
    need(live, "a hang would not be noticed: there is no liveness probe")
    need(live.get("periodSeconds", 10) * live.get("failureThreshold", 3) <= 60, "a hang would go unnoticed for over a minute")
    time.sleep(12)
    pods = c.pods("search")
    need(pods and all(s["restartCount"] == 0 and s["ready"] for p in pods for s in p["status"]["containerStatuses"]), "the pod was restarted again")


def no_endpoints(c):
    c.rolled_out("shop")
    c.rolled_out("shop-worker")
    time.sleep(3)
    out = c.sh("deploy/shop", "for i in $(seq 20); do curl -s -m 2 -o /dev/null -w '%{http_code} ' http://shop/healthz; done").stdout.split()
    good = out.count("200")
    need(good > 0, "http://shop does not answer")
    need(good == 20, f"only {good} of 20 requests succeed")


def blocked_dns(c):
    def reach(name):
        return c.sh("report", f"curl -s -m 3 -o /dev/null -w '%{{http_code}}' http://{name}/healthz").stdout == "200"
    c.k("wait", "--for=condition=Ready", "pod", "--all", "--timeout=40s")
    c.get("networkpolicy", "default-deny")
    need(any(reach("ledger") or time.sleep(1) for _ in range(6)), "report cannot reach ledger")
    vault = c.get("pod", "vault")["status"]["podIP"]
    need(not reach("vault") and not reach(f"{vault}:8080"), "report can now reach vault as well")
    # Not the API server: on a one-node cluster it runs on the pod's own node, and a NetworkPolicy never blocks that.
    need(c.sh("report", "curl -s -m 3 -o /dev/null http://kube-dns.kube-system.svc.cluster.local:9153/metrics").returncode != 0, "report can now reach other namespaces")


def missing_permission(c):
    c.rolled_out("watcher")
    need(any(c.can("watcher", "list", "configmaps") or time.sleep(1) for _ in range(5)), "the watcher still cannot list ConfigMaps")
    for verb, what, ns in [("get", "secrets", None), ("list", "pods", None), ("update", "configmaps", None), ("delete", "configmaps", None),
                           ("update", "deployments.apps", None), ("list", "configmaps", "kube-system")]:
        need(not c.can("watcher", verb, what, ns), f"too much access: the watcher may {verb} {what}{' in ' + ns if ns else ''}")
    time.sleep(5)
    need(c.k("logs", "deploy/watcher", "--tail=1").stdout.strip().endswith("200"), "the watcher still logs errors")


def full_disk(c):
    c.rolled_out("audit")
    limit = c.get("deployment", "audit")["spec"]["template"]["spec"]["volumes"][0]["emptyDir"].get("sizeLimit")
    need(limit, "the volume has no limit, so it can fill the node")

    pod = c.pods("audit")[0]["metadata"]["name"]  # always the same one: a new pod starts with a short log

    def size():
        out = c.sh(pod, "wc -c < /data/audit.log").stdout.strip()
        need(out.isdigit(), "the pod was evicted again, or /data/audit.log cannot be read")
        return int(out)
    # At 1 MB a second, 26 seconds pass the original 20 MB limit. A file that rotates shrinks at some point.
    sizes = []
    for _ in range(26):
        sizes.append(size())
        time.sleep(1)
    need(any(b < a for a, b in zip(sizes, sizes[1:])), f"the log still grows without end ({sizes[-1] // 1_000_000} MB so far)")
    need(max(sizes) < 18_000_000, "the log gets too close to the volume's limit")
    need(c.sh(pod, "tail -n 1 /data/audit.log | grep -c x").stdout.strip() == "1", "the newest lines are not in the log")


def stuck_rollout(c):
    need(c.get("resourcequota", "team")["spec"]["hard"] == {"requests.cpu": "300m"}, "the quota was changed")
    d = c.get("deployment", "gateway")
    need(d["spec"]["strategy"]["type"] == "RollingUpdate", "a release would stop every pod at once")
    c.rolled_out("gateway")
    pods = c.pods("gateway")
    need(len(pods) == 3, f"{len(pods)} pods are running, not 3")
    need(all({"name": "VERSION", "value": "2"} in p["spec"]["containers"][0]["env"] for p in pods), "not every pod runs version 2")
    # The next release must work too, and keep two pods up the whole time.
    c.k("set", "env", "deployment/gateway", "VERSION=3")
    lowest, end = 3, time.time() + 40
    while time.time() < end:
        s = c.get("deployment", "gateway")["status"]
        lowest = min(lowest, s.get("availableReplicas", 0))
        if s.get("updatedReplicas") == 3 == s.get("availableReplicas") == s.get("replicas"):
            break
    else:
        raise Wrong("the next release gets stuck again")
    need(lowest >= 2, f"only {lowest} pods were available during a release")


def blocked_maintenance(c):
    c.rolled_out("payments")
    time.sleep(3)
    pods, pdb = c.pods("payments"), c.get("pdb", "payments")["status"]
    need(len(pods) >= 2, "one pod is not enough: evicting it is an outage")
    need(pdb["disruptionsAllowed"] >= 1, "no pod may be evicted, so maintenance still hangs")
    need(pdb["disruptionsAllowed"] < len(pods), "maintenance may stop every pod at once")
    name = pods[0]["metadata"]["name"]
    body = json.dumps({"apiVersion": "policy/v1", "kind": "Eviction", "metadata": {"name": name, "namespace": c.ns}, "deleteOptions": {"dryRun": ["All"]}})
    p = c.raw("create", "--raw", f"/api/v1/namespaces/{c.ns}/pods/{name}/eviction", "-f", "-", stdin=body)
    need(p.returncode == 0, "the cluster still refuses to evict a pod")


CHECKS = {"01": crash_loop, "02": slow_start, "03": no_endpoints, "04": blocked_dns, "05": missing_permission,
          "06": full_disk, "07": stuck_rollout, "08": blocked_maintenance}


# ---- running exercises ----

def find(n):
    hits = sorted(CASES.glob(f"{n}*"))
    if len(hits) != 1:
        sys.exit(f"no exercise {n!r}; try: arena.py list")
    return hits[0]


def start(case, suffix=""):
    c = Cluster(f"arena-{case.name}{suffix}")
    stop(c)
    c.raw("create", "namespace", c.ns)
    p = c.k("apply", "-f", str(case / "broken.yaml"))
    if p.returncode:
        sys.exit(p.stderr)
    if case.name.startswith("07"):  # version 1 has to be running before version 2 can get stuck
        c.rolled_out("gateway", 90)
        c.k("set", "env", "deployment/gateway", "VERSION=2")
    return c


def stop(c):
    c.raw("delete", "clusterrolebinding", "-l", f"arena={c.ns}", "--ignore-not-found")
    c.raw("delete", "namespace", c.ns, "--ignore-not-found", "--timeout=60s")


def grade(case, c):
    try:
        CHECKS[case.name[:2]](c)
    except Wrong as e:
        return str(e)


def attempt(case, script):
    """Break it, apply a script, grade it. Returns None for a pass, or the grader's reason."""
    c = start(case, "" if script is None else f"-{script.stem}"[:20].rstrip("-"))
    try:
        time.sleep(4)
        if script:
            p = subprocess.run([str(script)], env={**os.environ, "NS": c.ns}, capture_output=True, text=True)
            if p.returncode:
                return f"SCRIPT FAILED {p.stderr.strip()}"
        return grade(case, c)
    finally:
        stop(c)


def pull_image():
    """Get the test image onto every node first, or a slow download looks like a broken pod."""
    c = Cluster("arena-pull")
    c.raw("create", "namespace", c.ns)
    image = re.search(r"image: (\S+)", (CASES / "03-no-endpoints/broken.yaml").read_text())[1]
    c.k("apply", "-f", "-", stdin=json.dumps({"apiVersion": "apps/v1", "kind": "DaemonSet", "metadata": {"name": "pull"}, "spec": {
        "selector": {"matchLabels": {"app": "pull"}}, "template": {"metadata": {"labels": {"app": "pull"}}, "spec": {
            "terminationGracePeriodSeconds": 1, "containers": [{"name": "pull", "image": image, "args": ["pause"]}]}}}}))
    p = c.k("rollout", "status", "daemonset/pull", "--timeout=300s")
    stop(c)
    if p.returncode:
        sys.exit(f"cannot pull {image}: {p.stderr}")


def selftest(only):
    pull_image()
    jobs = []
    for case in sorted(CASES.iterdir()):
        if not only or case.name[:2] in only:
            jobs += [(case, None, False), (case, case / "solution.sh", True)] + [(case, s, False) for s in sorted((case / "wrong").glob("*.sh"))]
    bad = 0
    with ThreadPoolExecutor(int(os.environ.get("JOBS", "6"))) as pool:
        for (case, script, should_pass), why in zip(jobs, pool.map(lambda j: attempt(*j[:2]), jobs)):
            ok = (why is None) == should_pass
            if ok and why:  # rejected, but for the right reason?
                source = (script or case / "broken.yaml").read_text()
                ok = re.search(re.search("^# expect: (.+)$", source, re.M)[1], why) is not None
            bad += not ok
            print(f"{'ok  ' if ok else 'FAIL'} {case.name:24} {script.stem if script else '(not fixed)':22} {'accepted' if why is None else 'rejected: ' + why}", flush=True)
    print(f"{len(jobs) - bad} of {len(jobs)} correct")
    return bad


if __name__ == "__main__":
    a = sys.argv[1:] or ["help"]
    if a[0] == "list":
        for case in sorted(CASES.iterdir()):
            print(case.name, "-", (case / "ticket.md").read_text().splitlines()[0].lstrip("# "))
    elif a[0] == "selftest":
        sys.exit(1 if selftest(a[1:]) else 0)
    elif a[0] in ("start", "grade", "stop") and len(a) == 2:
        case = find(a[1])
        c = Cluster(f"arena-{case.name}")
        if a[0] == "start":
            start(case)
            print((case / "ticket.md").read_text() + f"\nNamespace: {c.ns}")
        elif a[0] == "stop":
            stop(c)
        else:
            why = grade(case, c)
            print(f"Not yet: {why}" if why else "Fixed.")
            sys.exit(1 if why else 0)
    else:
        sys.exit(__doc__)
