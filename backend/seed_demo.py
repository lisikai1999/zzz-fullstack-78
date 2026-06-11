"""Demo seed script: registers nodes, creates a ReplicaSet, Service, and HPA."""
import asyncio
import httpx

BASE = "http://localhost:8000/api/v1"


async def main():
    async with httpx.AsyncClient(base_url=BASE, timeout=10) as c:
        # Register 3 simulated nodes
        nodes = [
            {"name": "node-alpha", "cpu_capacity": 4000, "memory_capacity": 8192,
             "labels": {"zone": "us-east", "tier": "frontend"}, "taints": [], "is_simulated": True},
            {"name": "node-beta", "cpu_capacity": 8000, "memory_capacity": 16384,
             "labels": {"zone": "us-west", "tier": "backend", "gpu": "true"},
             "taints": [{"key": "dedicated", "value": "ml", "effect": "NoSchedule"}], "is_simulated": True},
            {"name": "node-gamma", "cpu_capacity": 2000, "memory_capacity": 4096,
             "labels": {"zone": "us-east", "tier": "backend"}, "taints": [], "is_simulated": True},
        ]
        node_ids = []
        for n in nodes:
            r = await c.post("/nodes", json=n)
            node_ids.append(r.json()["id"])
            print(f"Created node: {n['name']} ({r.json()['id'][:8]})")

        # Create a ReplicaSet with 3 replicas
        rs_body = {
            "name": "web-server",
            "replicas": 3,
            "pod_template": {
                "image": "nginx:alpine",
                "cpu_request": 500,
                "memory_request": 256,
                "health_check": {"type": "tcp", "port": 80, "initial_delay_seconds": 3, "period_seconds": 10, "failure_threshold": 3},
                "node_selector": {},
                "tolerations": [],
                "affinity": {},
                "env": {"APP_ENV": "demo"},
            },
            "labels": {"app": "web", "version": "v1"},
        }
        r = await c.post("/replicasets", json=rs_body)
        rs_id = r.json()["id"]
        print(f"\nCreated ReplicaSet: web-server ({rs_id[:8]}), 3 replicas")

        await asyncio.sleep(3)  # Let scheduler pick them up

        # Create a Service targeting the web pods
        svc_body = {
            "name": "web-service",
            "selector": {"app": "web"},
            "port": 80,
            "target_port": 80,
        }
        r = await c.post("/services", json=svc_body)
        print(f"Created Service: web-service ({r.json()['id'][:8]})")

        # Create an HPA
        hpa_body = {
            "name": "web-hpa",
            "target_replica_set_id": rs_id,
            "min_replicas": 2,
            "max_replicas": 8,
            "target_cpu_utilization": 50,
            "cooldown_seconds": 30,
        }
        r = await c.post("/hpa", json=hpa_body)
        print(f"Created HPA: web-hpa ({r.json()['id'][:8]})")

        # Create a standalone pod with nodeSelector and tolerations
        special_pod = {
            "name": "ml-worker",
            "image": "python:3.11-slim",
            "cpu_request": 2000,
            "memory_request": 4096,
            "node_selector": {"gpu": "true"},
            "tolerations": [{"key": "dedicated", "value": "ml", "effect": "NoSchedule"}],
            "labels": {"app": "ml", "team": "data"},
        }
        r = await c.post("/pods", json=special_pod)
        print(f"\nCreated special pod: ml-worker ({r.json()['id'][:8]})")
        print("  → nodeSelector: gpu=true, tolerates dedicated=ml:NoSchedule")
        print("  → Should schedule only on node-beta")

        # Pod with anti-affinity
        anti_pod = {
            "name": "cache-primary",
            "image": "redis:alpine",
            "cpu_request": 200,
            "memory_request": 512,
            "affinity": {
                "pod_affinity": [{"label_key": "app", "label_value": "web"}],
                "pod_anti_affinity": [{"label_key": "app", "label_value": "ml"}],
            },
            "labels": {"app": "cache"},
        }
        r = await c.post("/pods", json=anti_pod)
        print(f"\nCreated pod: cache-primary ({r.json()['id'][:8]})")
        print("  → Prefers nodes with app=web pods, avoids nodes with app=ml pods")

        await asyncio.sleep(3)

        # Show final state
        print("\n--- Cluster State ---")
        r = await c.get("/cluster/status")
        st = r.json()
        print(f"Nodes: {st['nodes']}, Pods: {st['total_pods']}, Running: {st['running_pods']}")
        print(f"CPU: {st['cpu_allocated']}m / {st['cpu_capacity']}m")
        print(f"Memory: {st['memory_allocated']}MB / {st['memory_capacity']}MB")

        # Show scheduling decisions
        print("\n--- Recent Scheduling Decisions ---")
        r = await c.get("/scheduling-decisions")
        for d in r.json()[:5]:
            outcome_symbol = "✓" if d["outcome"] == "Bound" else "✗"
            node_name = ""
            if d["selected_node_id"]:
                nr = await c.get(f"/nodes/{d['selected_node_id']}")
                node_name = nr.json()["name"]
            print(f"  {outcome_symbol} Pod {d['pod_id'][:8]} → {node_name or 'UNSCHEDULED'}")

        print("\nDemo seed complete! Open http://localhost:5173 to view the dashboard.")


if __name__ == "__main__":
    asyncio.run(main())
