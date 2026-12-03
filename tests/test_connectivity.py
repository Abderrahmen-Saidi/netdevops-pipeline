import subprocess

def ping(src, dst_ip):
    """Run a ping from a lab node; return True if it succeeds."""
    result = subprocess.run(
        ["docker", "exec", f"clab-multisite-{src}", "ping", "-c", "2", "-W", "2", dst_ip],
        capture_output=True,
    )
    return result.returncode == 0

def test_site_a_reaches_site_b():
    assert ping("pc1", "10.2.2.10")

def test_site_b_reaches_site_a():
    assert ping("pc2", "10.1.1.10")
