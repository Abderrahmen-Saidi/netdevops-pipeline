#!/usr/bin/env python3
"""Validate network.yml before anything is generated or deployed.
Usage: validate.py [path-to-yaml]   (default: network.yml)"""
import ipaddress
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
ROLES = ("lan", "wan")


def check_structure(data):
    """Check that required fields exist, so later checks cannot crash."""
    if not isinstance(data, dict):
        return ["the file must contain a YAML mapping at the top level"]

    errors = []
    for key in ("lab_name", "images", "routers", "hosts", "links"):
        if key not in data:
            errors.append(f"missing top-level key '{key}'")
    if errors:
        return errors

    images = data["images"]
    if not isinstance(images, dict):
        errors.append("'images' must be a mapping with 'router' and 'host'")
    else:
        for key in ("router", "host"):
            if key not in images:
                errors.append(f"images: missing '{key}'")

    routers = data["routers"]
    if not isinstance(routers, dict) or not routers:
        errors.append("'routers' must be a non-empty mapping")
    else:
        for rname, r in routers.items():
            if not isinstance(r, dict):
                errors.append(f"router {rname}: must be a mapping")
                continue
            if "router_id" not in r:
                errors.append(f"router {rname}: missing 'router_id'")
            interfaces = r.get("interfaces")
            if not isinstance(interfaces, dict) or not interfaces:
                errors.append(f"router {rname}: 'interfaces' must be a non-empty mapping")
                continue
            for ifname, props in interfaces.items():
                if not isinstance(props, dict):
                    errors.append(f"{rname}:{ifname}: must be a mapping with 'ip' and 'role'")
                    continue
                for key in ("ip", "role"):
                    if key not in props:
                        errors.append(f"{rname}:{ifname}: missing '{key}'")
                if "role" in props and props["role"] not in ROLES:
                    errors.append(f"{rname}:{ifname}: role '{props['role']}' is invalid (use lan or wan)")

    hosts = data["hosts"]
    if not isinstance(hosts, dict):
        errors.append("'hosts' must be a mapping")
    else:
        for hname, h in hosts.items():
            if not isinstance(h, dict):
                errors.append(f"host {hname}: must be a mapping")
                continue
            for key in ("iface", "ip", "gateway"):
                if key not in h:
                    errors.append(f"host {hname}: missing '{key}'")

    links = data["links"]
    if not isinstance(links, list):
        errors.append("'links' must be a list")
    else:
        for n, link in enumerate(links, 1):
            if not (isinstance(link, list) and len(link) == 2
                    and all(isinstance(e, str) for e in link)):
                errors.append(f"link #{n}: must be a list of exactly two 'node:interface' strings")

    return errors


def validate(data):
    errors = check_structure(data)
    if errors:
        return errors

    routers = data["routers"]
    hosts = data["hosts"]
    links = data["links"]

    # --- 1. Every address must be valid, a real host address, and unique
    seen_ips = {}

    def register(owner, ip_str):
        ip_str = str(ip_str)
        if "/" not in ip_str:
            errors.append(f"{owner}: '{ip_str}' needs a prefix length like /24")
            return None
        try:
            ip = ipaddress.ip_interface(ip_str)
        except ValueError:
            errors.append(f"{owner}: '{ip_str}' is not a valid IP/prefix")
            return None
        if ip.version != 4:
            errors.append(f"{owner}: only IPv4 is supported ('{ip_str}')")
            return None
        net = ip.network
        if net.prefixlen <= 30:
            if ip.ip == net.network_address:
                errors.append(f"{owner}: {ip.ip} is the network address of {net}, not a host address")
            elif ip.ip == net.broadcast_address:
                errors.append(f"{owner}: {ip.ip} is the broadcast address of {net}, not a host address")
        if ip.ip in seen_ips:
            errors.append(f"duplicate IP {ip.ip}: used by {seen_ips[ip.ip]} and {owner}")
        seen_ips[ip.ip] = owner
        return ip

    iface_ip, iface_role = {}, {}
    for rname, r in routers.items():
        for ifname, props in r["interfaces"].items():
            key = f"{rname}:{ifname}"
            iface_ip[key] = register(key, props["ip"])
            iface_role[key] = props["role"]

    host_info = {}
    for hname, h in hosts.items():
        key = f"{hname}:{h['iface']}"
        ip = register(key, h["ip"])
        try:
            gw = ipaddress.IPv4Address(str(h["gateway"]))
        except ValueError:
            errors.append(f"{key}: gateway '{h['gateway']}' is not a valid IPv4 address")
            gw = None
        host_info[key] = (ip, gw)

    # --- 2. Router IDs must be valid and unique
    rids = {}
    for rname, r in routers.items():
        rid = str(r["router_id"])
        try:
            ipaddress.IPv4Address(rid)
        except ValueError:
            errors.append(f"{rname}: router_id '{rid}' is not a valid IPv4 address")
        if rid in rids:
            errors.append(f"duplicate router_id {rid}: {rids[rid]} and {rname}")
        rids[rid] = rname

    # --- 3. Links: endpoints exist, used once, both ends consistent
    used = set()
    link_networks = []
    for a, b in links:
        label = f"{a} <-> {b}"
        for end in (a, b):
            if end not in iface_ip and end not in host_info:
                errors.append(f"link {label}: endpoint '{end}' is not defined")
            if end in used:
                errors.append(f"{end} is used by more than one link")
            used.add(end)

        a_router, b_router = a in iface_ip, b in iface_ip
        a_host, b_host = a in host_info, b in host_info

        if a_router and b_router:
            ia, ib = iface_ip[a], iface_ip[b]
            for end in (a, b):
                if iface_role[end] != "wan":
                    errors.append(f"{end}: router-to-router link must use role 'wan'")
            if ia and ib:
                if ia.network != ib.network:
                    errors.append(f"subnet mismatch on link {label}: {ia} vs {ib}")
                link_networks.append((label, ia.network))
        elif (a_router and b_host) or (b_router and a_host):
            r_end, h_end = (a, b) if a_router else (b, a)
            rip = iface_ip[r_end]
            hip, gw = host_info[h_end]
            if iface_role[r_end] != "lan":
                errors.append(f"{r_end}: router-to-host link must use role 'lan'")
            if rip and hip:
                if hip.network != rip.network:
                    errors.append(f"subnet mismatch on link {label}: {rip} vs {hip}")
                if gw is not None and rip.ip != gw:
                    errors.append(f"{h_end}: gateway {gw} is not the router address {rip.ip}")
                link_networks.append((label, rip.network))
        elif a_host and b_host:
            errors.append(f"link {label}: host-to-host links are not supported")

    # --- 4. Every router interface and every host must be cabled
    for key in list(iface_ip) + list(host_info):
        if key not in used:
            errors.append(f"{key} is defined but not connected by any link")

    # --- 5. Different links must not share or overlap subnets
    for i in range(len(link_networks)):
        for j in range(i + 1, len(link_networks)):
            (l1, n1), (l2, n2) = link_networks[i], link_networks[j]
            if n1.overlaps(n2):
                errors.append(f"overlapping subnets: {l1} ({n1}) and {l2} ({n2})")

    return errors


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "network.yml"
    try:
        data = yaml.safe_load(path.read_text())
    except (OSError, yaml.YAMLError) as exc:
        print(f"cannot read {path}: {exc}")
        sys.exit(1)

    errors = validate(data)
    if errors:
        print(f"VALIDATION FAILED ({len(errors)} problem(s)) in {path}:")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)
    print(f"validation OK: {len(data['routers'])} routers, "
          f"{len(data['hosts'])} hosts, {len(data['links'])} links")


if __name__ == "__main__":
    main()
