<div align="center">

<img src="https://cdn.simpleicons.org/talos/FF7300" width="68" alt="">

# homelab

**Two Lenovo ThinkCentres, running the house.**

One repository, three reconcilers — Talos owns the nodes, Argo CD owns everything
inside the cluster, Terraform owns everything at the edge.
Whatever is not committed here does not survive.

<br/>

[![Talos Linux](https://img.shields.io/badge/Talos_Linux-v1.14.6-FF7300?style=for-the-badge&logo=talos&logoColor=white)](talos/)
[![Kubernetes](https://img.shields.io/badge/Kubernetes-two_nodes-326CE5?style=for-the-badge&logo=kubernetes&logoColor=white)](talos/patches/)
[![Argo CD](https://img.shields.io/badge/Argo_CD-10.18.0-EF7B4D?style=for-the-badge&logo=argo&logoColor=white)](argocd/)
[![Helm](https://img.shields.io/badge/Helm-charts_pinned-0F1689?style=for-the-badge&logo=helm&logoColor=white)](argocd/apps/)
[![Sealed Secrets](https://img.shields.io/badge/Sealed_Secrets-2.22.0-0075A8?style=for-the-badge)](AGENTS.md#this-repo-is-public)

[![Home Assistant](https://img.shields.io/badge/Home_Assistant-2026.12.2-18BCF2?style=for-the-badge&logo=homeassistant&logoColor=white)](apps/home-assistant/)
[![Frigate](https://img.shields.io/badge/Frigate-0.18.4-0E6BA8?style=for-the-badge)](apps/frigate/)
[![Grafana](https://img.shields.io/badge/Grafana-13.3.2-F46800?style=for-the-badge&logo=grafana&logoColor=white)](apps/grafana/)
[![Terraform](https://img.shields.io/badge/Terraform-Cloudflare-844FBA?style=for-the-badge&logo=terraform&logoColor=white)](terraform/cloudflare/)
[![Cloudflare](https://img.shields.io/badge/Cloudflare-tunnel_%2B_access-F38020?style=for-the-badge&logo=cloudflare&logoColor=white)](terraform/cloudflare/)

[![Terraform CI](https://github.com/matthenry87/homelab/actions/workflows/terraform.yml/badge.svg)](https://github.com/matthenry87/homelab/actions/workflows/terraform.yml)

<br/>

**2** nodes · **32** Argo CD Applications · **28** scrape jobs / **42** targets · **118k** active series · **3** months retention

</div>

---

<div align="center">

<table>
<tr>
<td align="center" width="110">
  <a href="talos/"><img src="https://cdn.simpleicons.org/talos/FF7300" width="44" alt=""><br/><sub><b>Talos Linux</b></sub></a>
</td>
<td align="center" width="110">
  <a href="talos/patches/"><img src="https://cdn.simpleicons.org/kubernetes/326CE5" width="44" alt=""><br/><sub><b>Kubernetes</b></sub></a>
</td>
<td align="center" width="110">
  <a href="argocd/"><img src="https://cdn.simpleicons.org/argo/EF7B4D" width="44" alt=""><br/><sub><b>Argo CD</b></sub></a>
</td>
<td align="center" width="110">
  <a href="argocd/apps/"><img src="https://cdn.simpleicons.org/helm/0F1689/FFFFFF" width="44" alt=""><br/><sub><b>Helm</b></sub></a>
</td>
</tr>
<tr>
<td align="center" width="110">
  <a href="apps/home-assistant/"><img src="https://cdn.simpleicons.org/homeassistant/18BCF2" width="44" alt=""><br/><sub><b>Home Assistant</b></sub></a>
</td>
<td align="center" width="110">
  <a href="apps/frigate/"><picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blakeblackshear/frigate/dev/docs/static/img/branding/logo-dark.svg">
    <img src="https://raw.githubusercontent.com/blakeblackshear/frigate/dev/docs/static/img/branding/logo.svg" width="44" alt="">
  </picture><br/><sub><b>Frigate</b></sub></a>
</td>
<td align="center" width="110">
  <a href="apps/mosquitto/"><img src="https://cdn.simpleicons.org/eclipsemosquitto/3C5280/8CA3C7" width="44" alt=""><br/><sub><b>Mosquitto</b></sub></a>
</td>
<td align="center" width="110">
  <a href="apps/influxdb/"><img src="https://cdn.simpleicons.org/influxdb/22ADF6" width="44" alt=""><br/><sub><b>InfluxDB</b></sub></a>
</td>
</tr>
<tr>
<td align="center" width="110">
  <a href="argocd/apps/victoria-metrics.yaml"><img src="https://github.com/VictoriaMetrics.png?size=120" width="44" alt=""><br/><sub><b>VictoriaMetrics</b></sub></a>
</td>
<td align="center" width="110">
  <a href="apps/grafana/"><img src="https://cdn.simpleicons.org/grafana/F46800" width="44" alt=""><br/><sub><b>Grafana</b></sub></a>
</td>
<td align="center" width="110">
  <a href="apps/metallb-config/"><picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/metallb/metallb/main/website/static/images/logo/metallb-white.png">
    <img src="https://raw.githubusercontent.com/metallb/metallb/main/website/static/images/logo/metallb-blue.png" width="44" alt="">
  </picture><br/><sub><b>MetalLB</b></sub></a>
</td>
<td align="center" width="110">
  <a href="apps/tailscale/"><img src="https://cdn.simpleicons.org/tailscale/242424/FFFFFF" width="44" alt=""><br/><sub><b>Tailscale</b></sub></a>
</td>
</tr>
<tr>
<td align="center" width="110">
  <a href="apps/cloudflared/"><img src="https://cdn.simpleicons.org/cloudflare/F38020" width="44" alt=""><br/><sub><b>Cloudflare</b></sub></a>
</td>
<td align="center" width="110">
  <a href="terraform/"><img src="https://cdn.simpleicons.org/terraform/844FBA" width="44" alt=""><br/><sub><b>Terraform</b></sub></a>
</td>
<td align="center" width="110">
  <a href=".github/workflows/terraform.yml"><img src="https://cdn.simpleicons.org/githubactions/2088FF" width="44" alt=""><br/><sub><b>Actions</b></sub></a>
</td>
<td align="center" width="110">
  <a href="apps/intel-gpu/"><img src="https://cdn.simpleicons.org/intel/0071C5" width="44" alt=""><br/><sub><b>Intel iGPU</b></sub></a>
</td>
</tr>
</table>

<sub>Marks belong to their respective owners and appear here only to identify what is running.</sub>

</div>

---

## How a change ships

```mermaid
flowchart LR
    dev["laptop or phone"] -->|"branch + PR"| gh["GitHub<br/>matthenry87/homelab"]
    gh -->|"pull_request"| ci["Actions<br/>fmt · validate · plan<br/>plan posted on the PR"]
    ci -.->|"review the plan"| gh
    gh -->|"squash merge"| main(("main"))
    main --> argo["Argo CD<br/>root app-of-apps"]
    main --> tf["Actions<br/>terraform apply"]
    argo -->|"sync · prune · selfHeal"| node["talos-m920q + talos-worker1<br/>33 Applications"]
    tf -->|"Cloudflare API"| edge["DNS · tunnel ingress · Access"]
    edge -.->|"cloudflared"| node
    main -.->|"talosctl apply-config<br/>by hand"| node
```

Three layers, three owners, and the same rule enforced three different ways:

- **Argo CD**, for everything inside the cluster. Every Application runs with
  `syncPolicy: {automated: {prune: true, selfHeal: true}}`, so `selfHeal`
  reverts a `kubectl apply`, `edit` or `scale` within minutes and `prune`
  deletes anything created outside git.
- **Terraform**, for everything at Cloudflare — all DNS in the zone, the
  tunnel's ingress list, the Access policies. `apply` *replaces* that ingress
  list rather than merging into it, which makes the Zero Trust dashboard
  effectively read-only for this tunnel: a hostname added by clicking is gone
  at the next merge.
- **Talos**, for the nodes. [`talos/gen.sh`](talos/gen.sh) renders the machine
  config from [`talos/patches/`](talos/patches/) every time, so the rendered
  output is disposable and an edit to it does not survive the next run.

**A fix that is not committed is not a fix.**

Conventions, and the traps that have already cost hours, live in
**[AGENTS.md](AGENTS.md)** — written for coding agents and equally for a human
doing the same work.

Two things are applied by hand. The machine config goes on with `talosctl` each
time it changes, and a change to the extensions also needs an upgrade to the new
Image Factory installer, which reboots the node:

```sh
talosctl apply-config -n 192.168.50.10 -f talos/controlplane.yaml
talosctl apply-config -n 192.168.50.11 -f talos/worker.yaml
talosctl upgrade -n <node> --image <the image in talos/patches/02-install.yaml>
```

The app-of-apps is applied once, when building the cluster from scratch:

```sh
kubectl apply -f argocd/root.yaml   # pulls in the other 33 Applications
```

Argo CD reads this repository over SSH with a read-only deploy key, so a public
repo and a private cluster are not in tension.

[`terraform/aws-ci/`](terraform/aws-ci/) is applied from a laptop too, on
purpose: it defines the roles CI assumes, so CI must not be in a position to
grant itself more.

## The machines

| | |
| --- | --- |
| Hardware | Two Lenovo ThinkCentre M920q, each i5-8500T · 16 GB RAM · 256 GB NVMe |
| OS | Talos Linux **v1.14.6** — immutable, API-managed, no shell |
| Control plane | `talos-m920q` at `192.168.50.10`, context `admin@home`. Also runs workloads, including everything with a local volume |
| Worker | `talos-worker1` at `192.168.50.11`. Second home for Traefik, cloudflared and CoreDNS, so ingress and DNS survive losing a pod or this node. Not failover for `talos-m920q`: the API, etcd and the local volumes are all there |
| Extensions | [Image Factory](talos/schematic.yaml) schematic: `i915`, `intel-ucode`, `mei`, `nut-client` |
| Acceleration | iGPU at `/dev/dri/renderD128`, advertised as `gpu.intel.com/i915` and used by Frigate for OpenVINO detection |
| Storage | `local-path` on `/var/mnt/local`, the default StorageClass |
| LoadBalancer | MetalLB in pure L2, pool [`192.168.50.220-227`](apps/metallb-config/pool.yaml) |
| Network | UniFi Cloud Gateway Ultra and U6+ access point, TP-Link TL-SG108PE PoE switch. The gateway hands out `.50`–`.199` and reserves `.10` and `.11` for the nodes |
| Power | CyberPower CP850PFCLCD UPS, read over USB by [`apps/nut/`](apps/nut/) |

Machine config is generated, never hand-edited: [`talos/gen.sh`](talos/gen.sh)
renders `controlplane.yaml` from [`talos/patches/`](talos/patches/) and
`worker.yaml` from [`talos/patches-worker/`](talos/patches-worker/), both over
`secrets.yaml`, and ends in `talosctl validate --strict`, so a deprecation
warning is a build failure. The rendered configs, `secrets.yaml` and
`talosconfig` are gitignored because they hold cluster private keys. So are the
two `*.local.yaml` patches that hold the UPS password; `gen.sh` stops if either
is missing, and [`nut-client.example.yaml`](talos/nut-client.example.yaml) is
the template. **Keep `secrets.yaml` backed up offline; without it the
cluster cannot be rebuilt.**

## The rack

<img src="docs/rack/front.svg" width="100%" alt="Front view of the 10-inch rack. On the roof, a Raspberry Pi in a console case and a yellow mascot. Then from the top: patch panel, TP-Link TL-SG108PE switch joined to it by eight short patch cords, UniFi gateway, vented blank, spare tray, second Lenovo, Lenovo M920q, vented blank, shelf of power bricks, open space and the PDU. A CyberPower 850VA UPS stands beside it. On the wall above, marked as planned: the access point, a HackRF One with a dipole, and a Zigbee coordinator.">

A 10-inch rack, drawn as 12U. The second Lenovo is `talos-worker1`. Every switch
port is patched to the jack with the same number: 1–4 are PoE for the access
point, the Zigbee coordinator and cameras, 5 and 6 are the servers, and 8 is the
gateway. 7 is patched but goes nowhere yet, and 9 and 10 are empty. The modem is
in the other corner of the room.

The wall mounts are planned, and not drawn to scale. The access point and the
Zigbee coordinator both use 2.4 GHz, so they go at least a metre apart and clear
of the metal rack.

**Open a view to trace its cables:**

<details>
<summary><b>Power</b> — wall, UPS, PDU, then everything else</summary>
<br>
<img src="docs/rack/power.svg" width="560" alt="The wall feeds the UPS, and a UPS battery outlet feeds the PDU. The PDU feeds the switch and both Lenovos through bricks on the shelf, and the gateway through its own adapter.">
</details>

<details>
<summary><b>Network</b> — modem, gateway, switch and patch panel</summary>
<br>
<img src="docs/rack/network.svg" width="560" alt="The modem feeds the gateway, which plugs into the back of patch panel jack 8. The M920q is on jack 5 and the second Lenovo on jack 6. Jacks 1 to 4 carry PoE to the access point, the Zigbee coordinator and cameras. Patch cords join each jack to the switch port with the same number; jack 7 has a cord but nothing behind it.">
</details>

<details>
<summary><b>UPS shutdown</b> — how the servers learn the battery is low</summary>
<br>
<img src="docs/rack/signal.svg" width="560" alt="The UPS reports to the M920q over USB. The second Lenovo reads the same status from the M920q through the switch.">

The M920q reads the UPS over USB through [`apps/nut/`](apps/nut/) and powers off
at 30% charge or 15 minutes of runtime, whichever comes first. The second Lenovo
reads the same status over the network. The switch has to be on battery too,
or that node never hears about the outage.
</details>

The drawings come from [`docs/rack/build.mjs`](docs/rack/build.mjs).

## What runs

| | Service | Role | On the LAN | On the internet |
| :-: | --- | --- | --- | --- |
| <img src="https://cdn.simpleicons.org/homeassistant/18BCF2" width="18"> | [Home Assistant](apps/home-assistant/) `2026.12.2` | The reason the cluster exists | `ha.home` · `192.168.50.10:8123` (hostNetwork) | `ha` · `ha-mobile` |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/blakeblackshear/frigate/dev/docs/static/img/branding/logo-dark.svg"><img src="https://raw.githubusercontent.com/blakeblackshear/frigate/dev/docs/static/img/branding/logo.svg" width="18" alt=""></picture> | [Frigate](apps/frigate/) `0.18.4` | NVR with OpenVINO detection on the iGPU | `frigate.home` · RTSP `192.168.50.223:8554` | `frigate` → `:8971` |
| <img src="https://cdn.simpleicons.org/eclipsemosquitto/3C5280/8CA3C7" width="18"> | [Mosquitto](apps/mosquitto/) `2.0.23` | MQTT broker, one user per client (Home Assistant, Frigate, smart bed, Xcel meter, Ulanzi clock, Claude usage sender) | `192.168.50.220:1883` | — |
| <img src="https://cdn.simpleicons.org/influxdb/22ADF6" width="18"> | [InfluxDB](apps/influxdb/) `1.11.8` | Home Assistant's long-term state history | ClusterIP `:8086` | — |
| <img src="https://github.com/VictoriaMetrics.png?size=120" width="18"> | [VictoriaMetrics](argocd/apps/victoria-metrics.yaml) | Metrics store, 3-month retention, 30 Gi | ClusterIP `:8428` | — |
| <img src="https://cdn.simpleicons.org/grafana/F46800" width="18"> | [Grafana](apps/grafana/) `13.3.2` | Dashboards and datasources, [provisioned from git](apps/grafana/dashboards/) | `grafana.home` | `grafana` |
| <img src="https://cdn.simpleicons.org/grafana/F46800" width="18"> | [Alloy](apps/k8s-monitoring/values.yaml) | Scrapes the cluster into VictoriaMetrics | — | — |
| <img src="https://cdn.simpleicons.org/traefikproxy/24A1C1" width="18"> | [Traefik](apps/traefik/) `v3.7.19` | Gateway API controller - every web app on one VIP, routed by Host, 2 replicas | `192.168.50.221` → `*.home` | the tunnel's origin |
| <img src="https://cdn.simpleicons.org/letsencrypt/003A70/FFFFFF" width="18"> | [cert-manager](argocd/apps/cert-manager.yaml) `v1.21.3` | Let's Encrypt wildcard via Cloudflare DNS-01 | — | — |
| <img src="https://cdn.simpleicons.org/argo/EF7B4D" width="18"> | [Argo CD](apps/argocd/) `10.18.0` | Reconciles everything in this repo | `argocd.home` | `argocd` |
| <img src="https://cdn.simpleicons.org/kubernetes/326CE5" width="18"> | [Headlamp](apps/headlamp/) `0.46.0` | Kubernetes UI, signed in with a service account token | `kubernetes.home` | `kubernetes` |
| <img src="https://cdn.simpleicons.org/cloudflare/F38020" width="18"> | [cloudflared](apps/cloudflared/) `2026.11.1` | Outbound-only tunnel, 2 replicas | — | the tunnel itself |
| <img src="https://cdn.simpleicons.org/tailscale/242424/FFFFFF" width="18"> | [Tailscale](apps/tailscale/) `v1.90.9` | Subnet router advertising `192.168.50.0/24` | — | tailnet only |
| 🕒 | Ulanzi clock (AWTRIX NG) | Not in the cluster - the tunnel goes straight to its web UI | `192.168.50.171` | `clock` |
| 📷 | [wyze-bridge](apps/wyze-bridge/) | Wyze cameras → RTSP and snapshots for HA | `:1984` / `:8554` | — |
| ⚡ | [xcel-itron2mqtt](apps/xcel-itron/) `1.2.0` | Smart meter → MQTT, with a [watchdog](apps/xcel-itron/watchdog.yaml) | — | — |
| 🛏️ | [smartbed-mqtt](apps/smartbed-mqtt/) `1.1.22` | Tempur Sleeptracker bed → MQTT, with [startup patches](apps/smartbed-mqtt/patch.js) | — | — |
| 🎙️ | [Whisper](apps/voice/whisper.yaml) `3.12.0` | Speech-to-text for Home Assistant's voice assistant | ClusterIP `:10300` | — |
| 🗣️ | [Piper](apps/voice/piper.yaml) `2.5.6` | Text-to-speech for the same | ClusterIP `:10200` | — |
| 🤖 | [Claude workstation](apps/claude-workstation/) | Always-on Claude Code with the usual CLIs, driven from the Claude app through Remote Control | `kubectl exec`, below | — |
| 🔋 | [NUT](apps/nut/) `2.8.5` | Reads the UPS over USB; the Talos `nut-client` extension powers the node off on low battery, and an [exporter](apps/nut/exporter.yaml) feeds Grafana | `192.168.50.10:3493` | — |
| 📡 | [HackRF](apps/hackrf/) `2024.02.1` | Sweeps 80–1000 MHz and graphs what is on the air, receive only | — | — |
| 🖨️ | [Obico](apps/obico/) `2026.12.5` | Watches the 3D printer camera for failed prints, with the AI running locally | `obico.home` | — |
| 💓 | [node-deadman](apps/node-deadman/) | Heartbeat pushed off-box every 5 min; an email goes out after 15 min of silence | — | healthchecks.io |

Plus the platform itself: `metallb` 0.16.2, `sealed-secrets` 2.22.0,
`metrics-server` 3.14.0, `local-path`, the Gateway API CRDs, the Intel GPU device
plugin, exporters for [Cloudflare](apps/cloudflare-exporter/),
[UniFi](apps/unpoller/), [Obico](apps/obico/exporter.py) and [blackbox](apps/blackbox/) probes, and the [namespaces](apps/namespaces/home.yaml)
that have to opt out of Pod Security `baseline` because Home Assistant, Frigate,
NUT, the HackRF and node-exporter need the host.

### The Claude workstation

A pod on `talos-worker1` that keeps `claude remote-control` running, so a session
can be started from a phone. It makes outbound connections only. For the first
sign-in, or just a shell (Ctrl+B then D leaves it running):

```sh
kubectl -n claude exec -it deploy/claude-workstation -- tmux -u attach
```

- **What survives a restart:** `/home/claude`, and nothing else. A tool to keep goes in
  the [Dockerfile](images/claude-workstation/Dockerfile), not `apt install`.
- **More directories:** add them to `~/.config/claude-rc/dirs`, one per line, and
  delete the pod. Each gets its own server.
- **Updating:** merge a change to `images/claude-workstation/`, then put the digest
  from the Actions job summary into the Deployment.
- **Cluster access:** read everything but Secrets, and delete pods. No exec.
- **No backup.** The volume lives on that one node, so push your work.

### Publishing something

One entry in `public_apps` in
[`terraform/cloudflare/terraform.tfvars`](terraform/cloudflare/terraform.tfvars)
creates the proxied CNAME, the tunnel ingress rule and the Cloudflare Access
gate together — which means it can be done from a phone, through the GitHub web
editor, and CI applies it on merge. Two deliberate asymmetries are worth knowing:

- **`ha-mobile` has `access = false`, and `ha` is gated with holes in it.** Not a
  preference — the companion app cannot complete a browser sign-in, and the
  Google Assistant smart-home Action POSTs to `/api/google_assistant`
  unattended, so a one-time-PIN gate would answer Google with a login page and
  silently kill every voice command. Home Assistant's own auth guards
  `ha-mobile` and the bypassed paths on `ha`.
- **Frigate publishes `:8971`, never `:5000`.** Port 5000 serves the same UI and
  API with auth bypassed entirely, so it is ClusterIP-only: off the LAN as well as
  off the internet. `terraform output access_unprotected` lists every
  hostname reachable with only the app's own password in front of it; an
  unexpected name in that list is a finding.

## Layout

```
talos/            Image Factory schematic, config patches, gen.sh
  patches/        the multi-document Talos 1.14 config, one concern per file
  patches-worker/ what differs for a worker node
argocd/
  root.yaml       the app-of-apps, applied once by hand at bootstrap
  apps/           33 Applications — Helm charts and the paths below
apps/             one directory per workload, kustomize + SealedSecrets
images/           container images built here and published to GHCR
docs/rack/        the rack drawings and the script that generates them
terraform/
  cloudflare/     all DNS in the zone, the tunnel's ingress list, Access policies
  aws-ci/         the OIDC roles CI assumes — applied from a laptop, so CI holds
                  no IAM rights of its own
.github/          terraform plan on PRs, apply on merge to main; image builds
AGENTS.md         conventions, and every trap that has already cost hours
```

Terraform state lives in S3, not here. Each Terraform directory has its own
README: **[cloudflare](terraform/cloudflare/README.md)** ·
**[aws-ci](terraform/aws-ci/README.md)**.

## House rules

- **Pin everything, and pin it behind.** Exact chart and image versions, never
  `latest`, never a floating major, and nothing newer than about two weeks — a
  homelab is not the place to find a day-one regression. Where upstream only
  ships a floating tag, [pin the digest](apps/wyze-bridge/wyze-bridge.yaml).
- **Secrets only via [Sealed Secrets](AGENTS.md#this-repo-is-public).** This repo
  is public. LAN addresses are accepted here; credentials, tokens, private keys
  and personal identifiers are not, so identities reach Terraform as `TF_VAR_*`
  from Actions secrets.
- **A tunnel authenticates nothing.** Cloudflare Access is what adds a login,
  and `access` defaults to `true` — opting out is the thing you have to justify
  in a comment.
- **Every container is sized.** `requests` for cpu *and* memory, a `limits` for
  memory only; never a cpu limit. A container with no requests is `BestEffort`,
  i.e. the first thing the kubelet evicts — which for `metallb-speaker` would
  drop every LoadBalancer VIP at once.
- **`main` is protected.** Pull request, squash only, no force-push.

## Known issues

- [ ] If power returns after a low-battery shutdown but before the UPS runs flat,
      the node never loses AC, so it stays off until someone presses the button.
      [`nut.yaml`](apps/nut/nut.yaml) explains why this isn't automated yet.
- [ ] The low-battery shutdown has only been tested against a simulated UPS, not
      with a real power cut.
- [ ] `deadman.yaml` runs `set -u` without `set -e`, so a failed `curl` still
      prints `pinged ok` and the Job still reports Complete. The off-box safety
      net is unaffected; the in-cluster signal can lie.
- [ ] No Grafana alert rules and no real contact point yet — only the stub
      receiver the chart ships.

## Roadmap

**Storage**

- [ ] NAS over NFS, so Frigate recordings and Home Assistant's 03:30 backup stop
      sharing the one NVMe with everything else
- [ ] An off-box copy of `grafana-data`, which holds the restored InfluxDB datasource and
      has no backup today

**Observability**

- [ ] Grafana unified alerting against the VictoriaMetrics datasource, with a
      contact point that has actually delivered a message

**Cluster**

- [ ] A third node, and then real etcd quorum across all three. Note before any
      etcd peer joins: `cluster.etcd.advertisedSubnets` is unset, so the member currently
      advertises its *Tailscale* address as its peer URL — harmless with no
      peers, not harmless with one. [AGENTS.md](AGENTS.md) has the order to
      fix it in.

**Home**

- [ ] The RLC-811A cameras into Frigate, with the
      RLC-811A powered by the PoE switch, and the dead Wyze units replaced
- [ ] ESPHome ESP32 Bluetooth proxies — Talos ships with `CONFIG_BT` unset, so
      the M920q's onboard Bluetooth is unusable and BLE has to arrive over the
      network

<div align="center">
<br/>
<sub>Two nodes, three reconcilers, and a git log that explains why.</sub>
</div>
