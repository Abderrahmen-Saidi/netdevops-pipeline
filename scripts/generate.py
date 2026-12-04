#!/usr/bin/env python3
"""Generate the Containerlab topology and the FRR configs from network.yml."""
import ipaddress
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined

ROOT = Path(__file__).resolve().parent.parent


def build_router(name, spec):
    interfaces, lan, wan, networks = [], [], [], []
    for ifname, props in spec["interfaces"].items():
        role = props["role"]
        if role not in ("lan", "wan"):
            raise ValueError(f"{name}:{ifname} has invalid role '{role}' (use lan or wan)")
        ip = ipaddress.ip_interface(props["ip"])
        interfaces.append({"name": ifname, "ip": props["ip"], "role": role})
        networks.append(str(ip.network))      # 10.1.1.1/24 -> 10.1.1.0/24
        (lan if role == "lan" else wan).append(ifname)
    return {
        "name": name,
        "router_id": spec["router_id"],
        "interfaces": interfaces,
        "lan": lan,
        "wan": wan,
        "networks": networks,
    }


def main():
    data = yaml.safe_load((ROOT / "network.yml").read_text())
    env = Environment(
        loader=FileSystemLoader(ROOT / "templates"),
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
        undefined=StrictUndefined,  # a typo in a variable name = error, not silent blank
    )

    routers = [build_router(n, s) for n, s in data["routers"].items()]
    hosts = [{"name": n, **s} for n, s in data["hosts"].items()]

    for r in routers:
        out = ROOT / "configs" / r["name"] / "frr.conf"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(env.get_template("frr.conf.j2").render(**r))
        print(f"generated {out.relative_to(ROOT)}")

    topo = env.get_template("topology.clab.yml.j2").render(
        lab_name=data["lab_name"],
        images=data["images"],
        routers=routers,
        hosts=hosts,
        links=data["links"],
    )
    out = ROOT / "topology" / "multisite.clab.yml"
    out.write_text(topo)
    print(f"generated {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
