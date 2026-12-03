#!/usr/bin/env python3
"""Validate network.yml before anything is generated or deployed.
Usage: validate.py [path-to-yaml]   (default: network.yml)"""
import ipaddress
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def validate(data):
    errors = []
    routers = data.get("routers", {})
    hosts = data.get("hosts", {})
    links = data.get("links", [])

    # --- 1. Every address must be valid and unique in the whole network
    seen_ips = {}

    def register(owner, ip_str):
        try:
            ip = ipaddress.ip_interface(ip_str)
        except ValueError:
            errors.append(f"{owner}: '{ip_str}' is not a valid IP/prefix")
            return None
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
        host_info[key] = (register(key, h["ip"]), h["gateway"])

    # --- 2. Router IDs must be valid and unique
    rids = {}
    for rname, r in routers.items():
        rid = r["router_id"]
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
            hip, gateway = host_info[h_end]
            if iface_role[r_end] != "lan":
                errors.append(f"{r_end}: router-to-host link must use role 'lan'")
            if rip and hip:
                if hip.network != rip.network:
                    errors.append(f"subnet mismatch on link {label}: {rip} vs {hip}")
                if str(rip.ip) != str(gateway):
                    errors.append(f"{h_end}: gateway {gateway} is not the router address {rip.ip}")
                link_networks.append((label, rip.network))
        elif a_host and b_host:
            errors.append(f"link {label}: host-to-host links are not supported")

    # --- 4. Every router interface must be cabled
    for key in iface_ip:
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
    data = yaml.safe_load(path.read_text())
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
