import collector


def test_bytes_human():
    assert collector.bytes_human(512) == "512 B"
    assert collector.bytes_human(2048).endswith("KB")


def test_system_info_has_hostname():
    info = collector.system_info()
    assert info["hostname"]
    assert info["cpu_logical"] >= 1


def test_live_metrics_shape():
    live = collector.live_metrics()
    assert 0 <= live["cpu"]["percent"] <= 100
    assert 0 <= live["memory"]["percent"] <= 100
    assert "partitions" in live["disks"]
    assert "interfaces" in live["network"]
    assert 0 <= live["health"]["score"] <= 100


def test_processes_and_connections():
    processes = collector.processes_info(limit=5)
    connections = collector.connections_info(limit=5)
    assert processes["total"] >= 1
    assert len(processes["items"]) <= 5
    assert connections["total"] >= 0
