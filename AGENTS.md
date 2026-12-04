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

Context is `admin@home`; the one node is `talos-m920q` at `192.168.50.10`.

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

## Gotchas that have already cost hours

| Thing | Trap |
| --- | --- |
| This shell is **zsh** | Unquoted `$VAR` does **not** word-split. Building a `kubectl` arg list in a variable collapses it into one argument. Use arrays. |
| Talos 1.14 config | Multi-document (`KubeNodeConfig`, `HostnameConfig`, …). Old v1alpha1 `machine.*` patches clash with it. |
| hostNetwork VPN pods | Tailscale put a `100.64/10` address on the host and kubelet re-registered the node with it. Pinned by `nodeIP.validSubnets` in `talos/patches/01-node.yaml` — watch for this with any future hostNetwork VPN. |
| Frigate ports | `:5000` is the **unauthenticated** port (`role: admin`, no credential, for anything that can reach it); `:8971` is the authenticated one. Only 8971 may face the internet. |
| Frigate detector | The bundled OpenVINO model is 300x300 and must be declared under `model:`, or the camera process dies with a buffer error that looks like a `/dev/shm` problem. Pin `detect: width/height` too. |
| Home Assistant `http:` | Migrated once into `.storage/http`, after which the YAML block is **ignored**. Edit `.storage/http` → `data.stable.trusted_proxies` and restart. |
| Frigate config | Lives in git; an initContainer copies it into the PVC on every start, so UI config edits are lost on restart. Git is the source of truth. |
| S3 backend in CI | Never put `profile = …` in the backend block — CI has no local AWS profile. Credentials come from the environment. |
| GitHub OIDC → AWS | Newer repos use **immutable subject claims**, so `sub` is `repo:<owner>@<ownerID>/<repo>@<repoID>:ref:…`, not `repo:owner/name:…`. A mismatch only ever says "Not authorized to perform sts:AssumeRoleWithWebIdentity". Check with `gh api repos/OWNER/REPO/actions/oidc/customization/sub`. |
| Talos etcd args | `cluster.etcd.extraArgs` is accepted into the `etcdspec` resource immediately, but `talosctl service etcd restart` is refused ("doesn't support restart operation via API"), so the change only takes effect **on the next boot**. `talosctl get etcdspec` shows the pending value while the running etcd still has the old one. kube-controller-manager and kube-scheduler, being static pods, do restart on apply. |
| Talos 1.14 deprecations | `.cluster.proxy`, `.cluster.controllerManager`, `.cluster.scheduler` and `.cluster.apiServer` are deprecated in favour of `KubeProxyConfig` / `KubeControllerManagerConfig` / `KubeSchedulerConfig` / `KubeAPIServerConfig` documents. `gen.sh` ends in `talosctl validate --strict`, so a deprecation warning is a **build failure** - use the typed documents. `.cluster.etcd` has no typed document yet and is not deprecated. |
| kube-proxy flags | kube-proxy runs with `--config=…`, and Talos' own reference says "most flags have no effect". `extraArgs: {metrics-bind-address: …}` will **not** move its metrics off localhost; that needs `KubeProxyConfig.config`. |
| Alloy scrape annotations | They are `k8s.grafana.com/*`, **not** `prometheus.io/*` - the latter are silently ignored. Service-level discovery scrapes through the Service VIP, so for anything with >1 replica annotate the **pod** instead or the scrape alternates between pods and corrupts counters. Never annotate both. |
| k8s-monitoring collector | The Alloy collector defaults to a **DaemonSet**, and every feature calls a validation that hard-fails a DaemonSet without clustering. `presets: [singleton]` is required, not tuning. `cluster.name` is also a hard `fail()`. Always `helm template` before merging - the render is a real gate. |
| k8s-monitoring presets vs. values | Presets are **deep-merged** with your values, they do not replace them. The `small` preset sets `limits: {cpu: 500m, memory: 512Mi}`; an explicit `alloy.resources` that only names `limits.memory` leaves `limits.cpu: 500m` alive in the render. Sizing presets were therefore dropped entirely - keep sizing in one place and never re-add `small`. Verified by rendering, not by reading. |
| k8s-monitoring selectors | A `labelSelectors` that matches nothing produces no job and **no error**. The alloy-operator labels pods after the collector (`app.kubernetes.io/name=alloy-metrics`, not `alloy`). Verify coverage with `count by (job) (up)` against the store, not with a green Argo app. |
| Argo CD + Alloy CR | Argo has no health check for `collectors.grafana.com/Alloy`, so the Application reports Healthy while Alloy CrashLoops on a bad config. Read `kubectl -n monitoring logs deploy/k8smon-alloy-metrics`. |
| MetalLB ships BGP you don't use | The chart defaults `frrk8s.enabled: true`, which adds a 5-container DaemonSet (plus 4 initContainers) and a statuscleaner Deployment - ~168Mi - even though this cluster is pure L2 (`L2Advertisement` only, zero `BGPPeer`/`BGPAdvertisement`/`FRRConfiguration`). It is disabled. Its status-cleaner template also has **no `resources` hook at all**, so that container could never be sized. Turning it off only removes `METALLB_BGP_TYPE` from the speaker; L2 announcement is a separate path. |
| Container resources convention | Every container sets `requests` for **cpu and memory** and a `limits` for **memory only**. Never set a cpu limit - CPU is compressible, so a limit buys throttling and protects nothing on one uncontended node. A container with no requests is `BestEffort`, i.e. the **first** thing the kubelet evicts; for `metallb-speaker` that would drop every LoadBalancer VIP at once. There is no LimitRange, so a new workload without a `resources:` block silently regresses to BestEffort - check QoS after any addition. |
| `kubeseal --merge-into` | Rewrites the target file as **JSON** regardless of input format, breaking this repo's all-YAML sealed secrets. Regenerate the whole SealedSecret with `kubeseal -o yaml` instead. To extend a hashed file like mosquitto's `passwd`, generate the new hash with the broker image's own binary via `kubectl exec` so the format is guaranteed to match. |
| Restarting a workload under `selfHeal` | Every app here runs `selfHeal: true`, so anything written onto a Deployment is reverted. `kubectl rollout restart` stamps `restartedAt` into the pod template; Argo reverts it and the pod rolls a **second** time. An annotation used to remember state is wiped the same way. In-cluster automation should `delete pod -l …` instead — it leaves the Deployment spec untouched, so there is no drift and no state to keep. |
| Tunnel hostnames behind Access | A gated hostname answers **302 at the Cloudflare edge**, before the request ever reaches cloudflared, so a 302 proves nothing about the tunnel or the origin. Only an `access = false` hostname actually exercises the path. Check the connectors directly: port-forward the cloudflared pod's `--metrics` port and read `/ready` (`readyConnections` > 0). Error **1033** with healthy connectors means the hostname is not routed to that tunnel, which DNS pointing at `<id>.cfargotunnel.com` alone does not guarantee. |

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
