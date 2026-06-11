import json


def score_least_requested(node: dict, pod: dict) -> dict:
    """Score based on remaining resources after scheduling (higher = more remaining %)."""
    cpu_cap = node["cpu_capacity"]
    mem_cap = node["memory_capacity"]
    cpu_after = cpu_cap - node["cpu_allocated"] - pod["cpu_request"]
    mem_after = mem_cap - node["memory_allocated"] - pod["memory_request"]

    cpu_score = (cpu_after / cpu_cap * 100) if cpu_cap > 0 else 0
    mem_score = (mem_after / mem_cap * 100) if mem_cap > 0 else 0
    score = (cpu_score + mem_score) / 2

    return {
        "scorer": "LeastRequested",
        "score": round(score, 2),
        "detail": {"cpu_remaining_pct": round(cpu_score, 2), "mem_remaining_pct": round(mem_score, 2)},
    }


def score_affinity(node: dict, pod: dict, pods_on_node: list[dict]) -> dict:
    """Score based on pod affinity/anti-affinity rules."""
    affinity_raw = pod.get("affinity")
    if isinstance(affinity_raw, str):
        affinity_raw = json.loads(affinity_raw)
    if not affinity_raw:
        return {"scorer": "Affinity", "score": 0, "detail": {"matches": []}}

    pod_affinity_terms = affinity_raw.get("pod_affinity", [])
    pod_anti_affinity_terms = affinity_raw.get("pod_anti_affinity", [])
    score = 0.0
    matches = []

    for term in pod_affinity_terms:
        for existing_pod in pods_on_node:
            labels = json.loads(existing_pod["labels"]) if isinstance(existing_pod["labels"], str) else existing_pod["labels"]
            if labels.get(term["label_key"]) == term["label_value"]:
                score += 10
                matches.append({"type": "affinity", "pod": existing_pod["name"], "term": term})
                break

    for term in pod_anti_affinity_terms:
        for existing_pod in pods_on_node:
            labels = json.loads(existing_pod["labels"]) if isinstance(existing_pod["labels"], str) else existing_pod["labels"]
            if labels.get(term["label_key"]) == term["label_value"]:
                score -= 10
                matches.append({"type": "anti-affinity", "pod": existing_pod["name"], "term": term})
                break

    return {"scorer": "Affinity", "score": round(score, 2), "detail": {"matches": matches}}
