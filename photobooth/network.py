"""Local-network HTTP service discovery for the photo booth."""

from __future__ import annotations

import ipaddress
import logging
import socket

from zeroconf import ServiceInfo, Zeroconf

logger = logging.getLogger(__name__)

SERVICE_TYPE = "_http._tcp.local."


def primary_ipv4() -> str:
    """Return the source address used for the default IPv4 route.

    Connecting a UDP socket selects a route and source address without sending
    a packet. The TEST-NET-1 address is intentional and is never contacted.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.connect(("192.0.2.1", 9))
        address = sock.getsockname()[0]
    parsed = ipaddress.ip_address(address)
    if parsed.is_loopback or parsed.is_link_local or parsed.is_unspecified:
        raise RuntimeError(
            f"No usable LAN IPv4 address found ({address}); set mdns.address"
        )
    return address


def _normalise_server(value: str) -> str:
    return value.rstrip(".") + "."


class MdnsAnnouncer:
    """Advertise the Flask server as a Bonjour/mDNS HTTP service."""

    def __init__(self, config: dict | None, host: str, port: int):
        self.config = config or {}
        self.host = host
        self.port = int(port)
        self._zeroconf: Zeroconf | None = None
        self._info: ServiceInfo | None = None
        self.url: str | None = None

    def start(self) -> str | None:
        if not self.config.get("enabled", False):
            return None
        if self._zeroconf is not None:
            return self.url

        try:
            host_address = ipaddress.ip_address(self.host)
            is_loopback = host_address.is_loopback
        except ValueError:
            is_loopback = self.host.lower() == "localhost"
        if is_loopback:
            raise RuntimeError("mDNS requires a non-loopback server host")

        address = self.config.get("address") or primary_ipv4()
        parsed_address = ipaddress.ip_address(address)
        if parsed_address.version != 4:
            raise RuntimeError("mdns.address must be an IPv4 address")
        if (
            parsed_address.is_loopback
            or parsed_address.is_link_local
            or parsed_address.is_unspecified
        ):
            raise RuntimeError("mdns.address must be a usable LAN IPv4 address")

        hostname = socket.gethostname().split(".", 1)[0]
        server = _normalise_server(self.config.get("server") or f"{hostname}.local")
        service_name = self.config.get("name") or "Liberty City Photo Booth"
        info = ServiceInfo(
            SERVICE_TYPE,
            f"{service_name}.{SERVICE_TYPE}",
            addresses=[socket.inet_aton(address)],
            port=self.port,
            properties={"path": "/", "app": "liberty-city-photobooth"},
            server=server,
        )

        zeroconf = Zeroconf(interfaces=[address])
        try:
            zeroconf.register_service(info)
        except Exception:
            zeroconf.close()
            raise

        self._zeroconf = zeroconf
        self._info = info
        self.url = f"http://{server.rstrip('.')}:{self.port}"
        logger.info(
            "Advertising %s via mDNS at %s (_http._tcp)",
            service_name,
            self.url,
        )
        return self.url

    def close(self) -> None:
        zeroconf = self._zeroconf
        info = self._info
        self._zeroconf = None
        self._info = None
        self.url = None
        if zeroconf is None:
            return
        try:
            if info is not None:
                zeroconf.unregister_service(info)
        except Exception as exc:
            logger.warning("Could not unregister mDNS service: %s", exc)
        finally:
            zeroconf.close()
