# Stage 16 — Kubernetes/GitOps Lab: Minikube → Hetzner k3s

> **Phase:** Phase 16 — Kubernetes & GitOps Lab (post-core stretch, ADR-0019)
> **Estimated duration:** 8–10 sessions (heavy-infrastructure days, 2.5 h max)
> **Status:** ⬜ Pending — scheduled after Phase 15 (Portfolio v1)
> **Prerequisites:** Phases 9–14 complete (Deploy Journal running in Compose
> production with backups + observability). ADR-0016 (product-first),
> ADR-0018 (database operation model), ADR-0019 (this lab's charter).

---

## Objective

Practice real-production Kubernetes behaviours on the *same* Deploy Journal
— declarative workloads, Helm packaging, ArgoCD GitOps reconciliation,
Ingress routing, load balancing across replicas, and **timed failure
drills** (pod/service/node loss) — first in a multi-node Minikube cluster on
the student's PC, then replicated from the same Git source to k3s on the
already-owned Hetzner server. The Compose production path stays in charge
unless measured drills earn a promotion decision (ADR-0019).

**HA honesty (ADR-0019 §4):** inter-server HA is real only with ≥2
schedulable nodes of capacity. A single Hetzner node practices service/pod
resilience for real and *simulates* node loss in Minikube — labelled as
such, never documented as production HA. No new server is bought without
explicit student pre-approval (ADR-0005).

## Scenario (real world)

*"The compose stack works in production. Now prove — on a disposable local
cluster first — that the same product survives a pod being deleted, a
service being tampered with, a worker node draining, and a bad rollout,
and that Git (not hand commands) is what brings it back. Then replicate
the identical definitions to the real server."*

## Concepts (why first)

- **Declarative vs imperative:** desired state in Git; controllers
  reconcile reality toward it (the jump from `docker compose up` to a
  scheduler that *continuously* converges).
- **Control plane / workers:** API server, scheduler, kubelet; pods are
  the unit, nodes are the machines — Minikube multi-node makes the
  distinction tangible (and deletable).
- **Workload primitives:** Deployment (replicas, rolling update/rollback),
  Service + Endpoints (load balancing across ready pods), probes
  (readiness gates traffic, liveness restarts), resources
  (requests/limits), HPA (CPU-driven scaling), PDB + anti-affinity
  (spread and protect during voluntary disruptions).
- **Ingress:** one entry point routing by host/path to Services;
  TLS termination (lab self-signed locally, cert-manager + free hostname
  on Hetzner from the Phase 13 domain).
- **Stateful data:** why PostgreSQL is the hard part — PVC/StatefulSet
  basics, and evaluating an operator (CloudNativePG) vs a single-instance
  lab database vs staying external. Backups remain `pg_dump` + restore
  drill (ADR-0018) regardless of engine.
- **Helm:** templated chart + values per environment instead of copy-pasted
  manifests; chart versioning and rollback.
- **GitOps / ArgoCD:** Applications sync Git→cluster; self-heal reverts
  manual drift; **ApplicationSets** generate one Application per
  environment/cluster from a single template (local Minikube, Hetzner
  prod) — the "same source, two clusters" pattern.
- **Failure evidence:** every drill is timed (detection, recovery,
  failed requests during a curl loop) — resilience claims need numbers.

## Checklist

### Session 0 — Gate: inventory, versions, honesty outcome

- [ ] Branch `feature/k8s-gitops-lab` from `develop`; record in session-log
- [ ] Inventory: PC RAM/CPU + Docker Desktop resources; Minikube/kubectl/Helm
      versions pinned; Hetzner server specs/arch/OS, existing services on it,
      node count (≥2 real nodes? capacity for a second node?)
- [ ] Record the HA outcome for Hetzner (real multi-node vs single-node +
      Minikube simulation) and confirm $0 (any extra server = explicit
      pre-approval first, ADR-0005/0019)
- [ ] Explain: control plane vs worker, scheduler, namespace, context;
      why Minikube multi-node first (free node-loss simulation)

### Session 1 — Minikube multi-node foundation

- [ ] Dedicated profile (e.g. `cicd-lab`), ≥1 control-plane + ≥2 workers,
      container driver, pinned Kubernetes minor matching kubectl
- [ ] Namespaces (`deploy-journal`, `argocd` reserved), metrics-server addon,
      `kubectl` context hygiene; profile create/delete script recorded
- [ ] Explain what happens when a worker node is deleted (preview drill)

### Session 2 — Workload: manifests → Deployment/Service/probes/HPA

- [ ] Plain manifests (base) for the app image from the registry by
      **immutable tag/digest**: Deployment replicas ≥3, non-root, resource
      requests/limits, readiness+liveness probes on `/health`
- [ ] ConfigMap (non-secret config) + Secret handling: only dummy values in
      Git; real secrets injected outside Git — explain why
- [ ] Service (ClusterIP) + EndpointSlice evidence that traffic spreads
      across ready replicas; rolling update + rollback by revision
- [ ] HPA demo (metrics-server): load → replica count reacts

### Session 3 — Data in the lab (PostgreSQL decision with evidence)

- [ ] Minimal path first: app drills against a single-instance lab
      PostgreSQL (StatefulSet + PVC on Minikube storage class), schema from
      `schema.sql`, `/health` green inside the cluster
- [ ] `pg_dump` → restore drill *inside* the cluster (ADR-0018 method,
      timed; counts verified) — data survives pod deletion, not PV deletion
- [ ] Evaluate (doc-only or sandbox): operator option (CloudNativePG) for a
      multi-instance in-cluster PostgreSQL on multi-node Minikube;
      record keep/reject with resource evidence

### Session 4 — Ingress & traffic

- [ ] ingress-nginx (Minikube addon): host/path routing to the Service,
      TLS in lab (local cert), repeated-request distribution evidence
- [ ] Explain ClusterIP vs NodePort vs Ingress, and where the Phase 13
      Nginx role goes in this topology (in-cluster ingress replaces it
      *inside the lab only*)

### Session 5 — Helm chart

- [ ] Chart the manifests: `values.yaml` per environment (local/prod),
      chart README + schema sanity, `lint`/`template` evidence
- [ ] Install/upgrade/rollback the release by chart version; app image
      still referenced by immutable tag/digest, never `:latest` in prod values

### Session 6 — GitOps: ArgoCD Application

- [ ] Install ArgoCD (pinned version) in-cluster; Application pointing at
      the Git repo + chart path + revision; sync policy explained
      (auto-sync + self-heal for local; manual/approval posture for prod)
- [ ] Drift drill: delete a pod, a Service, edit a ConfigMap live →
      ArgoCD detects and heals; evidence logged with timings

### Session 7 — ApplicationSet + resilience drills (Minikube multi-node)

- [ ] ApplicationSet (list/cluster generator) producing the local
      Application from one template; prod generator present but inert
      until a Hetzner cluster secret exists
- [ ] PDB + anti-affinity/topology spread added; replicas land on
      different workers (evidence)
- [ ] Drill set, each timed with a request loop counting failures:
      kill pod · delete Deployment · cordon+drain a worker · delete a
      worker node · bad-image rollout → rollback
- [ ] Baseline table vs Compose (deploy time, recovery time, failures)

### Session 8 — Replication to Hetzner (k3s)

- [ ] Pre-flight on the owned server: inventory from Session 0 re-checked,
      existing services untouched/backed-up, firewall plan (SSH + 80/443;
      API server never public — SSH tunnel/VPN only)
- [ ] Install pinned k3s (single server node first; agents only if the
      Session 0 inventory found capacity/owned nodes), install ArgoCD,
      register the cluster with the same ApplicationSet (prod values,
      secrets injected outside Git)
- [ ] Ingress + TLS via cert-manager on the free Phase 13 hostname
      (lab subdomain); `/health` + timeline reachable over HTTPS

### Session 9 — Inter-server practice & promotion decision

- [ ] If ≥2 real nodes exist: drain/shutdown one node under traffic —
      pods reschedule, Ingress keeps serving; record real recovery time
      and any data-path caveat found (PostgreSQL placement!)
- [ ] If 1 node: rehearse production *migration* instead — traffic/DNS
      cutover rehearsal Compose↔k3s with rollback to Compose, and repeat
      the node-loss drill in Minikube; label it simulation in all evidence
- [ ] Apply the ADR-0019 promotion criteria with the drill table:
      keep Compose production (expected) or propose promotion by new ADR
- [ ] Cost audit: $0 confirmed (no new servers/services without approval)

### Close-out

- [ ] Final portfolio update: architectures (Compose + K8s lab), drill
      evidence table, demo video segment (failure → self-heal)
- [ ] Mentor Questions answered; session-log; execution-plan updated;
      `delivery-story.md` appended only with validated lab concepts

---

## Mentor Questions

1. What does the scheduler decide that `docker compose up` never had to?
2. A pod dies at 3 a.m.: what recreates it, what does ArgoCD add on top,
   and what is the difference between the two healings?
3. Why do replicas need probes *and* a Service before "3 replicas" means
   load balancing instead of three ways to fail?
4. Why is PostgreSQL the hard part of HA, and what did our drills prove —
   and not prove — about it?
5. ApplicationSet idea: what is generated, from what template, and why
   does that beat hand-writing two Applications?
6. On one Hetzner node, which of our drills are real and which are
   simulated? Defend the label in the evidence.
7. Ingress in the lab vs Nginx in Phase 13: what job is the same, what
   job moved?
8. Promotion decision: state the measured criteria and your verdict —
   keep Compose or promote K8s — in one defensible paragraph.

## Report (student fills after the session)

### What I did

### How it works / why

### Commands I used

| Command | Why I used it |
|---|---|
| `minikube start -p cicd-lab --nodes=3 …` | Multi-node lab cluster (node-loss drills need ≥2 workers) |
| `kubectl rollout history …` | Prove rollback by revision inside the cluster |
| `argocd app …` | GitOps sync/self-heal evidence |

### Problems encountered

| Problem | Investigation | Solution |
|---|---|---|
| … | … | … |

### Lessons learned / self-explanation

> In your own words: what the cluster did automatically that Compose never
> did, where the honest limits were (nodes, stateful data), and whether
> the measured drills justify promoting this beyond a lab.

### Evidence

- [ ] Inventory + HA outcome recorded (Session 0 gate)
- [ ] Multi-node topology + replica spread screenshots
- [ ] Drill log: each failure with timings + failed-request counts
- [ ] Helm lint/template + ArgoCD synced/health screenshots (both clusters)
- [ ] Restore drill inside the cluster (counts verified)
- [ ] Promotion decision table vs Compose baseline; $0 cost audit
- [ ] Session log + execution plan updated; memory synced

> 🚀 **Next:** the portfolio already published in Phase 15 is updated with
> this lab's evidence — the honest closing story is "Compose in
> production, Kubernetes proven in drills, decision measured".
