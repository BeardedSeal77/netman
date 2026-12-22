# Business

Why netman exists, what it must achieve, and the obligations it carries.

## Purpose

The owner runs a small fleet: an always-on TrueNAS server, a main Windows
desktop, and more machines and smart-home devices over time. Routine
administration of those machines means walking to them or opening a remote
desktop session: waking a sleeping PC, restarting a service, removing an app,
checking why a machine is slow, lifting a CPU pin for a long simulation.

netman replaces that with one private portal, the way Intune or an RMM tool does
for a company, sized for a household and owned end to end.

## Business requirements

| ID | Requirement |
|---|---|
| BR-1 | Wake any managed machine remotely, from the always-on host. |
| BR-2 | Show the live health of every machine: online or offline, CPU, memory, disk, network. |
| BR-3 | Start, stop and restart services on a machine remotely, and change their start type. |
| BR-4 | Install, upgrade and uninstall applications on a machine remotely. |
| BR-5 | View and enable or disable startup items (Run keys, Startup folder, scheduled tasks). |
| BR-6 | Enforce machine policies continuously, and lift them temporarily on demand. The first policy is CPU affinity for the WSL virtual machine. |
| BR-7 | Every remote action is authorised, audited and revocable. |
| BR-8 | Nothing is exposed to the public internet. |
| BR-9 | The on-machine agent stays slim: small memory and CPU footprint, one file to deploy. |
| BR-10 | Leave room for smart-home devices to join the same platform later. |

## Objectives and key results

**O-1. Administer the home fleet from one portal.**
- KR-1.1: Every Windows machine the owner uses is enrolled.
- KR-1.2: Waking a machine, restarting a service and uninstalling an app are done
  from the portal, with no remote desktop session.
- KR-1.3: A long simulation can get all CPU cores, and the pin returns afterwards
  by itself, with no manual script.

**O-2. Secure by construction.**
- KR-2.1: Zero listeners reachable from the public internet.
- KR-2.2: 100% of commands and policy changes have a complete audit trail.
- KR-2.3: The kill switch is tested: a disabled agent acts on nothing.

**O-3. A slim agent.**
- KR-3.1: Idle agent working set under the agreed target (proposed: 50 MB, see
  [questions.md](questions.md) Q-008).
- KR-3.2: Idle agent CPU under 1%.
- KR-3.3: Deployment is one self-contained executable.

## KPIs

| ID | KPI | How it is read |
|---|---|---|
| KPI-1 | Agent idle memory (MB) | Agent self-report in telemetry |
| KPI-2 | Command success rate (%) | SUCCEEDED / all terminal commands, from `command` |
| KPI-3 | Median command latency (s) | Issue time to RESULT, from `command_event` |
| KPI-4 | Agents online (%) | ONLINE agents / ENROLLED agents |
| KPI-5 | Policy conformance (%) | CONFORMING assignments / active assignments |

## Obligations

netman is legitimate self-administration of machines the owner owns. Because the
agent runs as SYSTEM, compromising netman means compromising every machine, so
these obligations hold in every phase:

- Tailscale-only networking; no port forwards; no public DNS for any netman service.
- Each agent has its own revocable identity and may only reach its own subjects
  on the bus.
- Every command and policy change is recorded with who, what and when.
- No general-purpose remote shell unless the owner explicitly decides otherwise
  ([questions.md](questions.md) Q-005).
- The public repository never contains real addresses or credentials.

## Roles (RASCI)

| Activity | Owner | Claude sessions |
|---|---|---|
| Decide scope, names, priorities | R, A | C |
| Design and document | A | R |
| Build core and agent | A | R |
| Deploy on TrueNAS | A | R (with the owner's go) |
| Approve high-impact actions on machines | R, A | I |
