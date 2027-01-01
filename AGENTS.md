# Working in this repo

For coding agents, and for humans doing the same work. `README.md` has the
layout; this file is the conventions and the things that are easy to get wrong.

## The cluster is GitOps. Do not change it directly.

Every Argo CD application here runs with:

```yaml
syncPolicy: {automated: {prune: true, selfHeal: true}}
```

`selfHeal` reverts a `kubectl apply`, `edit` or `scale` against a managed object
within minutes, and `prune` deletes anything you create outside git. A fix that
is not committed is not a fix. Change the manifest, merge it, let Argo sync.

Commands that are fine because they do not change desired state:

```sh
kubectl logs / exec / describe / get
kubectl -n <ns> rollout restart deploy/<name>   # restarts pods, no spec change
```

Context is `admin@home`. Two nodes: `talos-m920q` at `192.168.50.10` (control
plane, and it runs workloads too) and `talos-worker1` at `192.168.50.11`.

## This repo is public

Nothing secret goes in a commit. LAN addresses and MACs are already here and
that is accepted; **credentials, tokens, private keys and `talosconfig` are
not.** Personal identifiers are also worth keeping out — an email address in
`terraform.tfvars` tells a reader exactly which accounts to phish to reach the
cluster, so identities belong in a GitHub Actions secret passed as `TF_VAR_*`.

Never read, print or paste the contents of:

```
talos/secrets.yaml   talos/talosconfig   talos/controlplane.yaml
```

They hold cluster private keys, they are gitignored, and nothing you need to do
requires their contents. Real secrets go through Sealed Secrets — encrypt with
`kubeseal` (0.31.0, at `~/.local/bin`) and commit the sealed output, which is
safe to publish by design.

## Pin versions, and pin them behind

Every image and chart gets an exact version — never `latest`, never a floating
major. **Choose something at least two weeks old**; a homelab is not the place
to find a day-one regression. If upstream only ships a floating tag, pin the
digest instead, with a comment saying which version it is
(`apps/wyze-bridge/` does this and explains why).

## Publishing something to the internet

One entry in `public_apps` in `terraform/cloudflare/terraform.tfvars` creates
the DNS record, the tunnel ingress rule and the Cloudflare Access gate
together. Read `terraform/cloudflare/README.md` first — especially:

- **A tunnel authenticates nothing.** Access is what adds a login, and
  `access` defaults to `true` so opting out is the thing you have to justify.
- **Point at the app's authenticated port.** Several apps serve the same UI on
  two ports with different auth; publishing the wrong one puts the app on the
  internet wide open. Verify with a request that *should* need a login and
  check you get `401`, not `200`.
- The Cloudflare token is never on disk. CI applies on merge to `main`; plans
  are posted to the PR.

## Merging

The `main` ruleset requires a pull request, allows squash merges only, and
blocks force pushes and branch deletion. Push a branch and open a PR.

**A stacked PR must be retargeted BEFORE it is merged.** GitHub only
auto-retargets a child PR when the base branch is deleted, and the ruleset
blocks deletion - so after the parent merges, the child still points at the
parent's branch. Merging it then squashes onto that feature branch instead of
`main`, and **nothing fails**: the PR says MERGED, the branch moves, and
`main` is untouched. Terraform CI applies on push to `main`, so a tfvars change
merged this way is silently never applied - which happened to the Home
Assistant tunnel flip (#29) on 2026-12-06 and was only caught by looking at the
live mapping. Run `gh pr edit <n> --base main` the moment the parent merges,
and check `git log origin/main` for the commit before believing it shipped.

## Gotchas that have already cost hours

| Thing | Trap |
| --- | --- |
| This shell is **zsh** | Unquoted `$VAR` does **not** word-split. Building a `kubectl` arg list in a variable collapses it into one argument. Use arrays. |
| Talos 1.14 config | Multi-document (`KubeNodeConfig`, `HostnameConfig`, …). Old v1alpha1 `machine.*` patches clash with it. |
| hostNetwork VPN pods | Tailscale put a `100.64/10` address on the host and kubelet re-registered the node with it. Pinned by `nodeIP.validSubnets` in `talos/patches/01-node.yaml` — watch for this with any future hostNetwork VPN. |
| Frigate ports | `:5000` is the **unauthenticated** port (`role: admin`, no credential, for anything that can reach it); `:8971` is the authenticated one. Only 8971 may face the internet, and since the Service split 5000 is ClusterIP-only so it is off the LAN too, except two exact GET paths for the printer camera (`apps/frigate/httproute-printer-cam.yaml`) - never widen those to a prefix. A `LoadBalancer` Service publishes **every** one of its ports on the external IP, which is why keeping RTSP on a VIP used to force 5000 onto the LAN with it. `tls.enabled: false` makes 8971 plain HTTP for Traefik while keeping its authentication - Frigate treats auth and TLS as separate concerns. |
| Frigate detector | The bundled OpenVINO model is 300x300 and must be declared under `model:`, or the camera process dies with a buffer error that looks like a `/dev/shm` problem. Pin `detect: width/height` too. |
| Home Assistant `http:` | Migrated once into `.storage/http`, after which the YAML block is **ignored**. Edit `.storage/http` → `data.stable.trusted_proxies` and restart. |
| Frigate config | Lives in git; an initContainer copies it into the PVC on every start, so UI config edits are lost on restart. Git is the source of truth. |
| S3 backend in CI | Never put `profile = …` in the backend block — CI has no local AWS profile. Credentials come from the environment. |
| GitHub OIDC → AWS | Newer repos use **immutable subject claims**, so `sub` is `repo:<owner>@<ownerID>/<repo>@<repoID>:ref:…`, not `repo:owner/name:…`. A mismatch only ever says "Not authorized to perform sts:AssumeRoleWithWebIdentity". Check with `gh api repos/OWNER/REPO/actions/oidc/customization/sub`. |
| Installing or rebuilding a node | BIOS settings for an M920q, on `M1UKT79A`: Secure Boot off, CSM off, After Power Loss **Power On**, Enhanced Power Saving off, USB first in the boot order. USB first means a forgotten Talos stick boots instead of the installed system, so pull it once the install finishes. `UnattendedInstallConfig` has `wipe: true`: applying a config to a node in maintenance mode erases `/dev/nvme0n1` without asking. |
| Talos etcd args | `cluster.etcd.extraArgs` is accepted into the `etcdspec` resource immediately, but `talosctl service etcd restart` is refused ("doesn't support restart operation via API"), so the change only takes effect **on the next boot**. `talosctl get etcdspec` shows the pending value while the running etcd still has the old one. kube-controller-manager and kube-scheduler, being static pods, do restart on apply. |
| etcd peer URL, before a second control-plane node | `cluster.etcd.advertisedSubnets` is unset, so the only etcd member advertises its **Tailscale** address as its peer URL (`https://100.x:2380`). Harmless alone, and workers are unaffected because they do not run etcd. Before another control-plane node joins: set `advertisedSubnets: [192.168.50.0/24]`, reboot (see the row above), then check `talosctl etcd members`. Do not assume the setting rewrites the URL of a member that already exists; do not go on until PEER URLS shows `192.168.50.10`. Never set `listenSubnets`: kube-apiserver reaches etcd on loopback. |
| Talos 1.14 deprecations | `.cluster.proxy`, `.cluster.controllerManager`, `.cluster.scheduler` and `.cluster.apiServer` are deprecated in favour of `KubeProxyConfig` / `KubeControllerManagerConfig` / `KubeSchedulerConfig` / `KubeAPIServerConfig` documents. `gen.sh` ends in `talosctl validate --strict`, so a deprecation warning is a **build failure** - use the typed documents. `.cluster.etcd` has no typed document yet and is not deprecated. |
| kube-proxy flags | kube-proxy runs with `--config=…`, and Talos' own reference says "most flags have no effect". `extraArgs: {metrics-bind-address: …}` will **not** move its metrics off localhost; that needs `KubeProxyConfig.config`. |
| Alloy scrape annotations | They are `k8s.grafana.com/*`, **not** `prometheus.io/*` - the latter are silently ignored. Service-level discovery scrapes through the Service VIP, so for anything with >1 replica annotate the **pod** instead or the scrape alternates between pods and corrupts counters. Never annotate both. |
| k8s-monitoring collector | The Alloy collector defaults to a **DaemonSet**, and every feature calls a validation that hard-fails a DaemonSet without clustering. `presets: [singleton]` is required, not tuning. `cluster.name` is also a hard `fail()`. Always `helm template` before merging - the render is a real gate. |
| k8s-monitoring presets vs. values | Presets are **deep-merged** with your values, they do not replace them. The `small` preset sets `limits: {cpu: 500m, memory: 512Mi}`; an explicit `alloy.resources` that only names `limits.memory` leaves `limits.cpu: 500m` alive in the render. Sizing presets were therefore dropped entirely - keep sizing in one place and never re-add `small`. Verified by rendering, not by reading. |
| k8s-monitoring selectors | A `labelSelectors` that matches nothing produces no job and **no error**. The alloy-operator labels pods after the collector (`app.kubernetes.io/name=alloy-metrics`, not `alloy`). Verify coverage with `count by (job) (up)` against the store, not with a green Argo app. |
| k8s-monitoring duplicate container series | `clusterMetrics.kubeletResource` (kubelet `/metrics/resource`) exports `container_cpu_usage_seconds_total` and `container_memory_working_set_bytes` with the **same labels** as cadvisor, under job `integrations/kubernetes/resources`. With both on, every `sum()` over them reads exactly double - found 2026-12-13 when the dashboard showed 13.7 GiB used on a node using 7.7 GiB, and Frigate at 98% of its limit while really at 49%. `max`/ratio panels hid it. It is disabled. Check with `count by (job) (container_memory_working_set_bytes{container!=""})` - one job only. |
| Argo CD + Alloy CR | Argo has no health check for `collectors.grafana.com/Alloy`, so the Application reports Healthy while Alloy CrashLoops on a bad config. Read `kubectl -n monitoring logs deploy/k8smon-alloy-metrics`. |
| MetalLB ships BGP you don't use | The chart defaults `frrk8s.enabled: true`, which adds a 5-container DaemonSet (plus 4 initContainers) and a statuscleaner Deployment - ~168Mi - even though this cluster is pure L2 (`L2Advertisement` only, zero `BGPPeer`/`BGPAdvertisement`/`FRRConfiguration`). It is disabled. Its status-cleaner template also has **no `resources` hook at all**, so that container could never be sized. Turning it off only removes `METALLB_BGP_TYPE` from the speaker; L2 announcement is a separate path. |
| Container resources convention | Every container sets `requests` for **cpu and memory** and a `limits` for **memory only**. Never set a cpu limit - CPU is compressible, so a limit buys throttling and protects nothing on uncontended nodes. A container with no requests is `BestEffort`, i.e. the **first** thing the kubelet evicts; for `metallb-speaker` that would drop every LoadBalancer VIP at once. There is no LimitRange, so a new workload without a `resources:` block silently regresses to BestEffort - check QoS after any addition. |
| `kubeseal --merge-into` | Rewrites the target file as **JSON** regardless of input format, breaking this repo's all-YAML sealed secrets. Regenerate the whole SealedSecret with `kubeseal -o yaml` instead. To extend a hashed file like mosquitto's `passwd`, generate the new hash with the broker image's own binary via `kubectl exec` so the format is guaranteed to match. |
| Restarting a workload under `selfHeal` | Every app here runs `selfHeal: true`, so anything written onto a Deployment is reverted. `kubectl rollout restart` stamps `restartedAt` into the pod template; Argo reverts it and the pod rolls a **second** time. An annotation used to remember state is wiped the same way. In-cluster automation should `delete pod -l …` instead — it leaves the Deployment spec untouched, so there is no drift and no state to keep. |
| Gateway API route placement | An `HTTPRoute`'s `backendRefs` may only target Services in **its own namespace** without a `ReferenceGrant`, so routes live beside their backend (ns `home`, `frigate`, `argocd`), not beside the Gateway. The Gateway's listeners are therefore `allowedRoutes.namespaces.from: All`. Argo CD's own route rides in the chart's `extraObjects`, because `apps/argocd/` is Helm-values-only. A dashboard uid rule has an analogue here: a route whose hostname has no DNS record resolves nowhere, and a DNS record with no route answers **404 from Traefik**, which looks like a DNS fault and is not. |
| Traefik + cloudflared must be HTTPS | Traefik redirects `:80 -> :443` at the entrypoint, with no per-host exceptions, so an `http://` origin in `public_apps` loops: client -> Cloudflare -> tunnel -> `:80` -> redirect -> client. cloudflared also takes SNI and the name it verifies from the **service URL**, which is the in-cluster Service DNS name and is not on the certificate - so each entry needs `origin_request.origin_server_name` set to its public hostname. The Host header is forwarded untouched, which is what the routes match on. |
| Wildcard certs cover one label | `*.matthenry87.com` does **not** cover `grafana.home.matthenry87.com`. The Traefik certificate carries both SANs: the first for the tunnel's origin leg, the second for the LAN names. Also: the Secret must live in the **Gateway's** namespace - Gateway API resolves `certificateRefs` only there. |
| Traefik entrypoint timeouts | Default `readTimeout 60s` / `idleTimeout 180s`, which would cut a held-open stream. That is why Frigate's RTSP keeps its own VIP rather than going through a `TCPRoute`; a TCP proxy also only carries RTSP in TCP-interleaved mode, so a UDP-only client would break. For the same family of reasons mosquitto keeps `.220`: behind a proxy the broker logs Traefik's pod IP instead of the client's, and MetalLB's `allow-shared-ip` is no escape - sharers must both use `Cluster` policy, which SNATs, so sharing would lose the client IP at Traefik instead. |
| Gateway API CRDs need SSA | The schemas are far past the 256 KiB `last-applied-configuration` cap, so a client-side apply fails with `metadata.annotations: Too long` - the same failure as the Grafana dashboards ConfigMap. Also: the Traefik chart creates an IngressClass with `isDefaultClass: true` even when the Ingress provider is off, which would silently swallow any future Ingress. It is disabled. |
| k8s-monitoring, second collector | Adding `alloy-receiver` makes every already-enabled feature need an explicit `collector:`; without it the render hard-fails with *"The Annotation Autodiscovery feature requires a collector to be assigned."* And `applicationObservability` demands a destination that accepts **logs**, not just traces, or it fails with *"No destinations found that can accept logs…"* - so the OTLP destination keeps `logs: enabled: true` even though nothing sends OTLP logs. |
| kube-apiserver tracing on Talos 1.14 | Not possible cleanly. It needs `--tracing-config-file` pointing at a file **mounted into the static pod**, but `KubeAPIServerConfig` has no `extraVolumes` (only `image`, `extraArgs`, `env`, `resources`, `apiPort`, `certExtraSANs`, `startupProbes`). The deprecated `.cluster.apiServer.extraVolumes` conflicts with it (`V1Alpha1ConflictValidate`) **and** fails `gen.sh`'s `validate --strict`. Upstream (siderolabs/talos#14394) declined to restore it. Revisit on 1.15; do not re-investigate before then. |
| App-of-apps sync waves do not gate on freshness | A wave gate checks whether the child Application is **Healthy**, not whether it has synced the current commit. A child sitting `Synced/Healthy` at an *older* revision satisfies its wave instantly, so a later wave can run against resources that child has not created yet - each Application only re-reads git on its own ~3m refresh. Observed 2026-12-06: `cert-manager` (wave -5) failed four times with `namespaces "cert-manager" not found` while `namespaces` (wave -6) was still Synced at the previous commit. Any app whose namespace is owned by `apps/namespaces/` therefore needs a `retry` block; `kubectl -n argocd annotate app <name> argocd.argoproj.io/refresh=normal --overwrite` forces the child to re-read git and unblocks it immediately. |
| otlp destination + external secret | Declaring `secret: {create: false, name: ...}` on an otlp destination makes the chart reference **every** key the type knows about, not just the ones you set - the render emits `X-Scope-OrgID` from `data["tenantId"]` and a tls block reading `data["ca"]`/`["cert"]`/`["key"]`, which Alloy cannot evaluate against a secret that lacks them. Use `auth.usernameFrom`/`passwordFrom` with your own `remote.kubernetes.secret` in the collector's `extraConfig` instead; the destination then stays "embedded" and unset keys render as nothing. The extraConfig lands in the same root scope as the destination's `otelcol.auth.basic`, which is what lets the expressions resolve. Alloy labels cannot contain dashes. |
| Client IP at Traefik | One proxy, three different answers. The **access log** overrides `ClientHost` with `X-Forwarded-For` when the entrypoint trusts the peer. A **span** does not: `client.address` is `req.RemoteAddr` with no XFF handling, so every request through the tunnel traces as cloudflared's pod IP no matter what `forwardedHeaders.trustedIPs` says. The **metrics** have no client-IP label at all. Traces get the real address from `tracing.capturedRequestHeaders` (`CF-Connecting-IP`, edge-set and unforgeable from the internet; `X-Forwarded-For` is not a substitute because cloudflared appends to a client-supplied value). It arrives as `http.request.header.cf-connecting-ip` and the value is an **array**, so TraceQL matches element-wise: `{span.http.request.header.cf-connecting-ip = "203.0.113.7"}`. A LAN client can set the header itself, so it is only authoritative when `network.peer.address` is in the pod network. |
| Traefik latency buckets | The defaults are only `0.1, 0.3, 1.2, 5.0`. Four buckets make `histogram_quantile` meaningless - a p95 falls in the 0.3-1.2 gap and gets interpolated. `metrics.prometheus.buckets` is set explicitly. |
| Grafana provisioning `$VAR` | Grafana interpolates environment variables in provisioning files, which is how the Tempo datasource keeps the Grafana Cloud stack id out of this public repo. Use `$VAR`, **not** `${VAR}`: Grafana expands `${VAR}` first and then `$VAR`, so a value containing a literal `$` is expanded twice and silently truncated. Not supported inside dashboard JSON, only in provisioning config. |
| Tunnel hostnames behind Access | A gated hostname answers **302 at the Cloudflare edge**, before the request ever reaches cloudflared, so a 302 proves nothing about the tunnel or the origin. Only an `access = false` hostname actually exercises the path. Check the connectors directly: port-forward the cloudflared pod's `--metrics` port and read `/ready` (`readyConnections` > 0). Error **1033** with healthy connectors means the hostname is not routed to that tunnel, which DNS pointing at `<id>.cfargotunnel.com` alone does not guarantee. |
| A hostNetwork pod can still have a Service | A hostNetwork pod's `status.podIP` **is** the node IP, so a plain `ClusterIP` Service with a selector gets an EndpointSlice of `192.168.50.10:<port>` and any proxy can target it. Putting an app behind the Gateway therefore does **not** require taking it off the host network - which matters for Home Assistant, where `hostNetwork` is what makes zeroconf (`cast`, `samsungtv`, `thread`), SSDP (`upnp`, `dlna_dmr`), DHCP sniffing (`myq`, `reolink`) and go2rtc's UDP 8555 work at all. The backend sees a `10.244.0.0/16` peer **only from a pod on its own node** (locally delivered, so POSTROUTING never runs). From a pod on another node flannel masquerades, and the peer is **that node's IP**. HA answers **400** to `X-Forwarded-For` from an untrusted peer, so its `trusted_proxies` needs every other node Traefik can run on - `192.168.50.11/32` was added on 2026-12-28, after spreading Traefik (#60) broke `ha.home`. Add the next node's IP before it joins. Verified from `.storage/auth`, where `last_used_ip` holds real public addresses. |
| Websockets skew Traefik's latency panels, not its timeouts | A websocket is **one** request to Traefik, timed when it closes, so an hour-long tab arrives as a single ~3600s observation in the `+Inf` bucket. It does **not** move a p95 on its own - measured 2026-12-06, Grafana's route had 458 requests, `_sum` 3649s, exactly one observation past 10s, and a p95 of 0.08s with it in the data. What breaks is a sparse `rate()` window where socket closures are a big share of the completions. Every latency panel therefore drops the `+Inf` bucket (`JB` in `build_traefik.py`) rather than excluding a route by name, and "Requests past the top bucket" counts what that drops so a genuinely slow request cannot hide there. Two traps inside that: `histogram_quantile` over non-`+Inf`-terminated buckets works on **VictoriaMetrics only** (Prometheus returns NaN), and the top bucket's label value is **`le="10.0"`**, not `le="10"`, which matches nothing. Also don't wrap these counters in `increase(...[24h])` while the series are young - extrapolation inflated the count 100x. The timeouts are the opposite of a problem: Go clears both connection deadlines on hijack (`hijackLocked` -> `rwc.SetDeadline(time.Time{})`), so the 60s `readTimeout` cannot reach an upgraded connection. Long-lived **non**-upgraded streams (HA's `/api/mcp` SSE, MJPEG camera proxying) are the ones that would be cut at 60s; `readTimeout: 0` on the entrypoint is the fix if one ever is. |
| Pods do not rebalance when a node joins | The scheduler only places **new** pods. After `talos-worker1` joined, both cloudflared replicas and both CoreDNS replicas stayed on `talos-m920q`, so two replicas still meant one node. Traefik and cloudflared now carry a `topologySpreadConstraints` with `DoNotSchedule`: with a node down the replacement sits **Pending** by design while the survivor serves - that is not a fault, and `ScheduleAnyway` would stack them for good. CoreDNS belongs to Talos and only *prefers* separate nodes, so after a node outage check it and delete **one** pod if both share a node. |
| Claude workstation permissions | Its ServiceAccount is read-only plus pod delete, but the GitHub token on its volume acts as the owner. The ruleset asks for one approval, but the owner can bypass it, so assume that token can **merge** PRs and push straight to `main` - which is what Argo and Terraform act on. The `gh pr merge` deny in `images/claude-workstation/managed-settings.json` is a guardrail, not a boundary (`gh api` or `sudo` gets round it). If you are the agent in that pod: open the PR and leave merging to the owner. NetworkPolicy is no help either - plain flannel does not enforce it. |

## Verifying your work

Prefer evidence over assumption — most of the table above was written after
something looked fine and wasn't:

```sh
kubectl -n argocd get applications.argoproj.io        # Synced / Healthy
kubectl -n <ns> logs deploy/<app> --tail=50           # did it actually start
kubectl get pods -A -o custom-columns=\
NS:.metadata.namespace,POD:.metadata.name,QOS:.status.qosClass | grep BestEffort
                                                      # must return nothing
terraform -chdir=terraform/cloudflare fmt -check && … validate
terraform -chdir=terraform/cloudflare output access_unprotected
```

That last one lists every hostname reachable from the internet with only the
app's own password in front of it. An unexpected name in it is a finding.
