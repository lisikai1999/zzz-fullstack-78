import docker
from docker.errors import DockerException, NotFound


class DockerManager:
    def __init__(self):
        self._client = None

    @property
    def client(self):
        if self._client is None:
            try:
                self._client = docker.from_env()
            except DockerException:
                self._client = None
        return self._client

    async def create_container(self, pod: dict) -> str:
        import json
        if not self.client:
            return f"sim-{pod['id'][:8]}"
        image = pod["image"]
        name = f"mini-sched-{pod['name']}-{pod['id'][:8]}"
        env_raw = pod.get("env", "{}")
        env = json.loads(env_raw) if isinstance(env_raw, str) else env_raw
        cmd_raw = pod.get("command", "[]")
        command = json.loads(cmd_raw) if isinstance(cmd_raw, str) else cmd_raw

        container = self.client.containers.run(
            image,
            command=command or None,
            environment=env,
            name=name,
            detach=True,
            mem_limit=f"{pod['memory_request']}m",
            nano_cpus=int(pod["cpu_request"] * 1e6),
        )
        return container.id

    async def remove_container(self, container_id: str):
        if not self.client or container_id.startswith("sim-"):
            return
        try:
            container = self.client.containers.get(container_id)
            container.remove(force=True)
        except NotFound:
            pass

    async def restart_container(self, container_id: str) -> str:
        if not self.client or container_id.startswith("sim-"):
            return container_id
        try:
            container = self.client.containers.get(container_id)
            container.restart(timeout=5)
            return container.id
        except NotFound:
            return container_id

    async def get_stats(self, container_id: str) -> dict:
        if not self.client or container_id.startswith("sim-"):
            return {"cpu_percent": 0.0, "memory_mb": 0}
        try:
            container = self.client.containers.get(container_id)
            stats = container.stats(stream=False)
            cpu_delta = stats["cpu_stats"]["cpu_usage"]["total_usage"] - \
                stats["precpu_stats"]["cpu_usage"]["total_usage"]
            system_delta = stats["cpu_stats"]["system_cpu_usage"] - \
                stats["precpu_stats"]["system_cpu_usage"]
            cpu_percent = (cpu_delta / system_delta) * 100.0 if system_delta > 0 else 0.0
            memory_mb = stats["memory_stats"].get("usage", 0) / (1024 * 1024)
            return {"cpu_percent": cpu_percent, "memory_mb": memory_mb}
        except Exception:
            return {"cpu_percent": 0.0, "memory_mb": 0}

    async def get_container_ip(self, container_id: str) -> str:
        if not self.client or container_id.startswith("sim-"):
            return f"10.0.0.{hash(container_id) % 254 + 1}"
        try:
            container = self.client.containers.get(container_id)
            networks = container.attrs.get("NetworkSettings", {}).get("Networks", {})
            for net in networks.values():
                ip = net.get("IPAddress")
                if ip:
                    return ip
        except Exception:
            pass
        return "0.0.0.0"
