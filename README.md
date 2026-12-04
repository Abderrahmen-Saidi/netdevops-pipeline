# netdevops-pipeline

[![network-ci](https://github.com/Abderrahmen-Saidi/netdevops-pipeline/actions/workflows/network-ci.yml/badge.svg)](https://github.com/Abderrahmen-Saidi/netdevops-pipeline/actions/workflows/network-ci.yml)

A **network-as-code** project: a multi-site network is described once in a YAML file, validated, turned into router configurations, deployed as a virtual lab, and tested automatically, both on my machine and on every push to GitHub.

## Why

Changing routers by hand is slow and error-prone: a typo in a subnet is only discovered when something stops working. Software teams solved the same problem with Git and CI; this project applies those ideas to a network:

- the network is **data** (`network.yml`), the single source of truth
- configs are **generated**, never typed
- every change is **validated and tested** in a disposable digital twin before it is trusted

## The network

Three sites in a ring, running OSPF (area 0), built from FRRouting and Alpine Linux containers:

```
        10.1.1.0/24                          10.2.2.0/24
  pc1 ───────────── r1 ──── 10.0.0.0/30 ──── r2 ───────────── pc2
                     \                       /
                10.0.0.4/30             10.0.0.8/30
                       \                   /
                        └───────  r3  ────┘
                                   │ 10.3.3.0/24
                                  pc3
```

| Link | Subnet |
|---|---|
| r1 - r2 | 10.0.0.0/30 |
| r1 - r3 | 10.0.0.4/30 |
| r2 - r3 | 10.0.0.8/30 |
| Site LANs | 10.1.1.0/24, 10.2.2.0/24, 10.3.3.0/24 |

The ring gives OSPF an alternate path, so a single link failure must not cause an outage. The tests prove it.

## How it works

```
network.yml ─► validate ─► unit tests ─► generate ─► deploy twin ─► lab tests ─► destroy
 (the data)    (fast        (validator     (Jinja2     (Containerlab)  (OSPF, pings,  (always)
                checks)      is tested)    templates)                   failover)
```

The same chain runs in GitHub Actions on every push to `main` and every pull request. The cheap checks run first, so a bad change fails in seconds instead of after a full lab deployment. CI also regenerates the files and fails if the committed ones differ from what `network.yml` produces (drift check).

## What is tested

| Stage | What it checks |
|---|---|
| Validator | Duplicate IPs and router IDs, subnet mismatch between link ends, wrong host gateway, network/broadcast address used as host address, overlapping subnets, undefined or uncabled interfaces, missing fields |
| Unit tests | Each validator rule is proven with a deliberately broken network |
| OSPF | Every adjacency reaches `Full`; every router installs a route to every remote LAN through an OSPF neighbor |
| Connectivity | Every host can ping every other host |
| Addressing | Every router interface carries the address declared in `network.yml` (applied by FRR from the generated config) |
| Failover | For each WAN link: break it, prove traffic reroutes through the other path and all hosts stay reachable, restore it, prove the direct path returns |

Lab tests wait for convergence by polling (not fixed sleeps), and destructive tests run last and always restore the link, even when an assertion fails.

## Quick start

Requirements: Linux (developed on Ubuntu in a VMware VM), Docker, [Containerlab](https://containerlab.dev), Python 3, make.
Containerlab and Docker need root, so the `make` targets that touch the lab use `sudo` and may ask for your password.

```bash
git clone https://github.com/Abderrahmen-Saidi/netdevops-pipeline.git
cd netdevops-pipeline
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

make up       # validate, generate configs, deploy the lab
make test     # unit tests + lab tests
make down     # destroy the lab
```

| Command | What it does |
|---|---|
| `make validate` | Check `network.yml` |
| `make generate` | Validate, then regenerate topology and router configs |
| `make up` / `make down` | Deploy / destroy the lab |
| `make test-unit` | Validator tests (no lab needed, under a second) |
| `make test-lab` | Tests against the running lab |
| `make test` | Both |

## Adding a site

Edit only `network.yml`: add a router, a host, and the links, then run `make test`. Templates, topology and test expectations all derive from that file.

## Repository layout

```
network.yml                  the network, single source of truth
templates/                   Jinja2 templates (FRR config, Containerlab topology)
scripts/validate.py          pre-deployment checks
scripts/generate.py          renders templates into configs/ and topology/
configs/                     generated router configs (committed, drift-checked)
topology/                    generated Containerlab topology
tests/unit/                  validator tests
tests/lab/                   tests against the running lab
.github/workflows/           CI pipeline
```

## Design decisions

- **Lightweight twin.** FRR and Alpine containers instead of vendor VM images, so the whole lab runs on a laptop-class VM and on free CI runners. It tests routing logic, not vendor-specific syntax.
- **Generated files are committed**, and CI verifies they match the data, so a change to `network.yml` that was not regenerated cannot be merged unnoticed.
- **Tests derive expectations from `network.yml`**, so growing the network does not mean rewriting tests.

## Known limitations and roadmap

- IPv4 and single-area OSPF only.
- Failure detection relies on link-down events. A silent failure would take up to the OSPF dead interval (40 s) to detect; BFD would fix that.
- Planned: security policy between sites with tests that prove forbidden traffic is blocked, static analysis of configurations before deployment (for example with Batfish), a graph-connectivity check in the validator, automatic rollback, and proposing changes through pull requests (for example from my [FortiGate AI agent](https://github.com/Abderrahmen-Saidi/FortiGate-AI-Agent)).

## Related projects

- [Secure_Multisite_Network_Lab](https://github.com/Abderrahmen-Saidi/Secure_Multisite_Network_Lab): VLANs, OSPF, firewall and IPsec VPN lab
- [eve-ng_ansible_network-automation](https://github.com/Abderrahmen-Saidi/eve-ng_ansible_network-automation): Ansible automation for routers and switches
- [FortiGate-AI-Agent](https://github.com/Abderrahmen-Saidi/FortiGate-AI-Agent): natural-language firewall management with a deterministic safety layer

Developed and tested locally with Containerlab 0.83.0 and FRRouting 8.4.1. The CI pipeline installs the latest Containerlab release on every run, so it also acts as an early warning for upstream changes.
