from helpers import ping


def test_site_a_reaches_site_b():
    assert ping("pc1", "10.2.2.10")


def test_site_b_reaches_site_a():
    assert ping("pc2", "10.1.1.10")
