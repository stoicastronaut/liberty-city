import pytest

from photobooth.network import SERVICE_TYPE, MdnsAnnouncer


class FakeZeroconf:
    instances = []

    def __init__(self, interfaces):
        self.interfaces = interfaces
        self.registered = None
        self.unregistered = None
        self.closed = False
        self.__class__.instances.append(self)

    def register_service(self, info):
        self.registered = info

    def unregister_service(self, info):
        self.unregistered = info

    def close(self):
        self.closed = True


@pytest.fixture(autouse=True)
def clear_fake_zeroconf():
    FakeZeroconf.instances.clear()


def test_mdns_advertises_http_service_and_cleanly_unregisters(monkeypatch):
    monkeypatch.setattr("photobooth.network.Zeroconf", FakeZeroconf)
    announcer = MdnsAnnouncer(
        {
            "enabled": True,
            "name": "Liberty City Photo Booth",
            "server": "tsa.local",
            "address": "192.168.178.53",
        },
        host="0.0.0.0",
        port=8080,
    )

    assert announcer.start() == "http://tsa.local:8080"
    assert announcer.start() == "http://tsa.local:8080"
    assert len(FakeZeroconf.instances) == 1

    zeroconf = FakeZeroconf.instances[0]
    info = zeroconf.registered
    assert zeroconf.interfaces == ["192.168.178.53"]
    assert info.type == SERVICE_TYPE
    assert info.name == f"Liberty City Photo Booth.{SERVICE_TYPE}"
    assert info.server == "tsa.local."
    assert info.port == 8080
    assert info.parsed_addresses() == ["192.168.178.53"]
    assert info.properties[b"path"] == b"/"

    announcer.close()
    assert zeroconf.unregistered is info
    assert zeroconf.closed
    assert announcer.url is None


def test_mdns_disabled_does_not_create_a_responder(monkeypatch):
    def fail_if_created(*args, **kwargs):
        raise AssertionError("Zeroconf should not be created")

    monkeypatch.setattr("photobooth.network.Zeroconf", fail_if_created)
    announcer = MdnsAnnouncer({"enabled": False}, host="127.0.0.1", port=8080)

    assert announcer.start() is None
    announcer.close()


def test_mdns_rejects_loopback_server():
    announcer = MdnsAnnouncer(
        {"enabled": True, "address": "192.168.178.53"},
        host="127.0.0.1",
        port=8080,
    )

    with pytest.raises(RuntimeError, match="non-loopback"):
        announcer.start()


def test_mdns_uses_hostname_and_primary_lan_address_by_default(monkeypatch):
    monkeypatch.setattr("photobooth.network.Zeroconf", FakeZeroconf)
    monkeypatch.setattr("photobooth.network.primary_ipv4", lambda: "192.168.178.53")
    monkeypatch.setattr("photobooth.network.socket.gethostname", lambda: "tsa")
    announcer = MdnsAnnouncer({"enabled": True}, host="0.0.0.0", port=8080)

    assert announcer.start() == "http://tsa.local:8080"
    info = FakeZeroconf.instances[0].registered
    assert info.server == "tsa.local."
    assert info.parsed_addresses() == ["192.168.178.53"]
    announcer.close()
