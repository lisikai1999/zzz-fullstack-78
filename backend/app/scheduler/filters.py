import json


def filter_resource_fits(nodes: list[dict], pod: dict) -> list[dict]:
    """Filter nodes that have enough CPU and memory for the pod."""
    results = []
    for node in nodes:
        cpu_avail = node["cpu_capacity"] - node["cpu_allocated"]
        mem_avail = node["memory_capacity"] - node["memory_allocated"]
        passed = cpu_avail >= pod["cpu_request"] and mem_avail >= pod["memory_request"]
        results.append({
            "node_id": node["id"],
            "node_name": node["name"],
            "filter": "ResourceFits",
            "passed": passed,
            "reason": "" if passed else f"Insufficient resources: cpu_avail={cpu_avail}m mem_avail={mem_avail}MB",
        })
    return results


def filter_node_selector(nodes: list[dict], pod: dict) -> list[dict]:
    """Filter nodes whose labels match the pod's nodeSelector."""
    selector = json.loads(pod["node_selector"]) if isinstance(pod["node_selector"], str) else pod["node_selector"]
    if not selector:
        return [{"node_id": n["id"], "node_name": n["name"], "filter": "NodeSelector", "passed": True, "reason": ""} for n in nodes]

    results = []
    for node in nodes:
        labels = json.loads(node["labels"]) if isinstance(node["labels"], str) else node["labels"]
        passed = all(labels.get(k) == v for k, v in selector.items())
        results.append({
            "node_id": node["id"],
            "node_name": node["name"],
            "filter": "NodeSelector",
            "passed": passed,
            "reason": "" if passed else f"Labels don't match selector {selector}",
        })
    return results


def filter_taints_tolerations(nodes: list[dict], pod: dict) -> list[dict]:
    """Filter nodes whose taints are all tolerated by the pod."""
    tolerations = json.loads(pod["tolerations"]) if isinstance(pod["tolerations"], str) else pod["tolerations"]

    results = []
    for node in nodes:
        taints = json.loads(node["taints"]) if isinstance(node["taints"], str) else node["taints"]
        if not taints:
            results.append({"node_id": node["id"], "node_name": node["name"], "filter": "TaintToleration", "passed": True, "reason": ""})
            continue

        passed = True
        unmatched = []
        for taint in taints:
            if taint.get("effect") == "PreferNoSchedule":
                continue
            tolerated = False
            for tol in tolerations:
                if tol.get("operator") == "Exists" and tol.get("key") == taint["key"]:
                    if not tol.get("effect") or tol["effect"] == taint["effect"]:
                        tolerated = True
                        break
                elif tol.get("key") == taint["key"] and tol.get("value") == taint.get("value"):
                    if not tol.get("effect") or tol["effect"] == taint["effect"]:
                        tolerated = True
                        break
            if not tolerated:
                passed = False
                unmatched.append(f"{taint['key']}={taint.get('value', '')}:{taint['effect']}")

        results.append({
            "node_id": node["id"],
            "node_name": node["name"],
            "filter": "TaintToleration",
            "passed": passed,
            "reason": "" if passed else f"Untolerated taints: {', '.join(unmatched)}",
        })
    return results
