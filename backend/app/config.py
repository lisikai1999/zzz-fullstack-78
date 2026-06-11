from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    db_path: str = "cluster.db"
    docker_socket: str = "unix:///var/run/docker.sock"
    scheduler_interval: float = 1.0
    health_check_interval: float = 5.0
    hpa_interval: float = 15.0
    endpoint_sync_interval: float = 3.0
    replica_set_interval: float = 5.0

    # Scheduler scoring weights (must sum to 1.0)
    weight_least_requested: float = 0.6
    weight_affinity: float = 0.4

    # Simulated metrics: base CPU load ratio for idle pods
    sim_cpu_base_ratio: float = 0.25
    # Amplitude of the time-based oscillation (fraction of request)
    sim_cpu_wave_amplitude: float = 0.15
    # Period of the oscillation in seconds
    sim_cpu_wave_period: float = 120.0

    class Config:
        env_prefix = "MINI_SCHED_"


settings = Settings()
