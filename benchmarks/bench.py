import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from sf_smartfallback import Policy, Target, AllowedSet, Signal, Orchestrator, AllowEnforcer, AuditLog

def build(n):
    pols, sets = [], []
    for i in range(n):
        d = f"dom{i}"
        sets.append(AllowedSet(f"s{i}", d, (Target(f"p{i}",2,True,"eu"), Target(f"f{i}",2,True,"eu"))))
        pols.append(Policy(f"pol{i}",1,d,f"p{i}",(f"f{i}",),f"s{i}",dwell_s=0,cooldown_s=0))
    return pols, sets

def run():
    for n in (10, 100):
        pols, sets = build(n)
        o = Orchestrator(pols, sets, AllowEnforcer(), AuditLog(b"bench"), trusted_sources={"smartfeed","smartsim"})
        sig = lambda i,v: [Signal("smartfeed",f"dom{i}","success_rate",v), Signal("smartsim",f"dom{i}","success_rate",v)]
        ticks = 2000
        t0 = time.perf_counter()
        for k in range(ticks):
            v = 0.4 if k % 2 == 0 else 0.99
            allsig = [s for i in range(n) for s in sig(i, v)]
            o.step(allsig, now=float(k))
        dt = time.perf_counter() - t0
        tps = ticks / dt
        print(f"  {n:4d} policies x {ticks} ticks: {dt:6.2f}s  -> {tps:8.0f} ticks/s  "
              f"({tps*n:9.0f} policy-evals/s)  audit_events={len(o.audit.events)}")

if __name__ == "__main__":
    print("sf-smartfallback throughput (2 vCPU, deterministic core):")
    run()
