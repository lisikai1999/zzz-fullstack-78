import pytest
from app.scheduler.filters import filter_resource_fits, filter_node_selector, filter_taints_tolerations
from app.scheduler.scorers import score_least_requested, score_affinity


def make_node(id="n1", name="node-1", cpu_cap=4000, mem_cap=8192, cpu_alloc=0, mem_alloc=0, labels=None, taints=None):
    return {
        "id": id, "name": name,
        "cpu_capacity": cpu_cap, "memory_capacity": mem_cap,
        "cpu_allocated": cpu_alloc, "memory_allocated": mem_alloc,
        "labels": labels or "{}", "taints": taints or "[]",
        "status": "Ready", "is_simulated": 1,
    }


def make_pod(id="p1", cpu_req=500, mem_req=256, node_selector=None, tolerations=None, affinity=None, labels=None):
    return {
        "id": id, "name": "test-pod",
        "cpu_request": cpu_req, "memory_request": mem_req,
        "node_selector": node_selector or "{}",
        "tolerations": tolerations or "[]",
        "affinity": affinity or "{}",
        "labels": labels or "{}",
    }


class TestFilters:
    def test_resource_fits_pass(self):
        nodes = [make_node(cpu_alloc=1000, mem_alloc=2000)]
        pod = make_pod(cpu_req=500, mem_req=256)
        results = filter_resource_fits(nodes, pod)
        assert results[0]["passed"] is True

    def test_resource_fits_fail_cpu(self):
        nodes = [make_node(cpu_alloc=3800)]
        pod = make_pod(cpu_req=500)
        results = filter_resource_fits(nodes, pod)
        assert results[0]["passed"] is False

    def test_resource_fits_fail_memory(self):
        nodes = [make_node(mem_alloc=8000)]
        pod = make_pod(mem_req=500)
        results = filter_resource_fits(nodes, pod)
        assert results[0]["passed"] is False

    def test_node_selector_match(self):
        nodes = [make_node(labels='{"zone": "us-east", "tier": "web"}')]
        pod = make_pod(node_selector='{"zone": "us-east"}')
        results = filter_node_selector(nodes, pod)
        assert results[0]["passed"] is True

    def test_node_selector_no_match(self):
        nodes = [make_node(labels='{"zone": "us-west"}')]
        pod = make_pod(node_selector='{"zone": "us-east"}')
        results = filter_node_selector(nodes, pod)
        assert results[0]["passed"] is False

    def test_node_selector_empty(self):
        nodes = [make_node()]
        pod = make_pod(node_selector='{}')
        results = filter_node_selector(nodes, pod)
        assert results[0]["passed"] is True

    def test_taint_tolerated(self):
        nodes = [make_node(taints='[{"key":"dedicated","value":"ml","effect":"NoSchedule"}]')]
        pod = make_pod(tolerations='[{"key":"dedicated","value":"ml","effect":"NoSchedule"}]')
        results = filter_taints_tolerations(nodes, pod)
        assert results[0]["passed"] is True

    def test_taint_not_tolerated(self):
        nodes = [make_node(taints='[{"key":"dedicated","value":"ml","effect":"NoSchedule"}]')]
        pod = make_pod(tolerations='[]')
        results = filter_taints_tolerations(nodes, pod)
        assert results[0]["passed"] is False

    def test_taint_exists_operator(self):
        nodes = [make_node(taints='[{"key":"dedicated","value":"ml","effect":"NoSchedule"}]')]
        pod = make_pod(tolerations='[{"key":"dedicated","operator":"Exists","effect":"NoSchedule"}]')
        results = filter_taints_tolerations(nodes, pod)
        assert results[0]["passed"] is True

    def test_no_taints(self):
        nodes = [make_node(taints='[]')]
        pod = make_pod()
        results = filter_taints_tolerations(nodes, pod)
        assert results[0]["passed"] is True


class TestScorers:
    def test_least_requested_empty_node(self):
        node = make_node(cpu_cap=4000, mem_cap=8192, cpu_alloc=0, mem_alloc=0)
        pod = make_pod(cpu_req=500, mem_req=256)
        result = score_least_requested(node, pod)
        assert result["score"] > 80

    def test_least_requested_busy_node(self):
        node = make_node(cpu_cap=4000, mem_cap=8192, cpu_alloc=3500, mem_alloc=7500)
        pod = make_pod(cpu_req=200, mem_req=256)
        result = score_least_requested(node, pod)
        assert result["score"] < 10

    def test_affinity_boost(self):
        node = make_node()
        pod = make_pod(affinity='{"pod_affinity":[{"label_key":"app","label_value":"web"}],"pod_anti_affinity":[]}')
        pods_on_node = [{"name": "web-1", "labels": '{"app":"web"}'}]
        result = score_affinity(node, pod, pods_on_node)
        assert result["score"] == 10

    def test_anti_affinity_penalty(self):
        node = make_node()
        pod = make_pod(affinity='{"pod_affinity":[],"pod_anti_affinity":[{"label_key":"app","label_value":"cache"}]}')
        pods_on_node = [{"name": "cache-1", "labels": '{"app":"cache"}'}]
        result = score_affinity(node, pod, pods_on_node)
        assert result["score"] == -10

    def test_no_affinity(self):
        node = make_node()
        pod = make_pod()
        result = score_affinity(node, pod, [])
        assert result["score"] == 0
