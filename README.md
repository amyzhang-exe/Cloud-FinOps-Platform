# Cloud FinOps Platform

**INFO 49971 — Cloud Economics | Sheridan College | Team Term Project**

A local cloud financial operations platform that combines AWS-style pricing discovery, billing analysis, hypothetical infrastructure modelling, cost estimation, purchasing-model comparison, workload simulation, rightsizing, cost optimization, budget management, allocation, storage lifecycle analysis and executive reporting. The application uses Streamlit for interactive dashboards and Floci for emulated AWS pricing APIs.

The objective is to help users understand cloud expenditure, evaluate cost-saving alternatives, and make evidence-based decisions without provisioning real cloud infrastructure.

> **Integration status — December 17, 2026:** The shared `develop` branch at commit `6616007f6bd73189ad472d1e3468188a5118af58` contains all thirteen assigned module dashboards and the executive Home page (14 navigation entries). INT.4 verified 451 passing tests and 271 passing subtests. Full integrated browser acceptance, final financial reconciliation and the specific reporting limitations below remain pending.

## Contents

- [Project scope and module ownership](#project-scope-and-module-ownership)
- [Architecture and data flow](#architecture-and-data-flow)
- [Getting started](#getting-started)
- [Using the platform](#using-the-platform)
- [Reproducible demonstration](#reproducible-demonstration)
- [Project structure](#project-structure)
- [Testing and verification](#testing-and-verification)
- [Pricing and financial conventions](#pricing-and-financial-conventions)
- [Persistence and security](#persistence-and-security)
- [Limitations and next steps](#limitations-and-next-steps)
- [Documentation](#documentation)

## Project scope and module ownership

| ID | Functional module | Current integrated status |
|---|---|---|
| M1 | Cloud Service Pricing Explorer — Nawaf | Implemented |
| M2 | Cloud Cost Explorer — Chen | Implemented |
| M3 | Cloud Infrastructure Configuration Builder — Nawaf | Implemented |
| M4 | Cloud Infrastructure Cost Estimator — Nawaf | Implemented |
| M5 | Cloud Pricing Model Comparison — Nawaf | Implemented |
| M6 | Cloud Workload Simulator — Amy | Implemented |
| M7 | Intelligent Cost Optimization Engine — Amy | Implemented |
| M8 | Cost Reporting and Visualization — Chen | Implemented |
| M9 | Cloud Budget Management — Chen | Implemented |
| M10 | Resource Utilization and Rightsizing Analysis — Amy | Implemented |
| M11 | Cost Allocation and Resource Tagging — Chen | Implemented |
| M12 | Infrastructure Scaling and Auto Scaling Cost Analysis — Amy | Implemented |
| M13 | Storage Lifecycle and Backup Cost Optimization — Chen | Implemented |

All assigned dashboard files are present: Nawaf (four), Amy (four) and Chen (five). Chen also implements the shared Home page. Implementation presence and automated regression success do not replace end-to-end functional acceptance.

### Nawaf — pricing, infrastructure and financial estimation

- **M1:** Service discovery, catalogue retrieval and filtering, normalized billing dimensions, local pricing persistence, documented supplementary rates, and Spot price history.
- **M3:** Creation and management of hypothetical infrastructure scenarios, service-specific configuration validation, quantities and per-resource consumption.
- **M4:** Traceable monthly, annual, daily and average-hourly financial estimates, resource/service breakdowns, tiered pricing, explicit incomplete-coverage handling and saved historical estimates.
- **M5:** Comparable EC2 On-Demand, Reserved Instance, Savings Plan and Spot alternatives, S3 storage-class comparisons, signed savings, independent infrastructure projections and CSV export.

### Amy — simulation and optimization

- **M6:** Low, medium and high workload simulation, required EC2 capacity and compute expenditure.
- **M7:** Rule-based optimization opportunities, ranked recommendations, non-overlapping resource savings, budget/management savings target and summary CSV export.
- **M10:** Synthetic CPU, memory, network and storage utilization analysis, projected headroom and potential EC2 rightsizing savings.
- **M12:** Fixed versus dynamically scaled EC2 fleets, capacity shortfalls, instance-hours, load-balancer costs and conditional savings.

### Chen — cost management, governance and reporting

- **M2:** Daily/monthly expenditure, service and region breakdowns, period comparison and billing CSV export. Attempts Floci Cost Explorer retrieval and explicitly identifies simulated fallback data.
- **M8:** Management summary, financial trends, service/region/department breakdowns, budget performance, optimization recommendations and CSV/PDF export. Reuses M7's projected compute savings and M13's lifecycle/backup savings.
- **M9:** Configurable departmental budget limits and warning thresholds, simulated expenditure comparison and optional Floci Budgets retrieval/creation.
- **M11:** Tag compliance audit, untagged/incomplete-resource detection, allocation by department/project/environment, session-based tag overrides and CSV export. Optional tagging API probe and sample S3 seeding operate against Floci.
- **M13:** Synthetic storage inventory and access-pattern grouping, storage class cost comparison, alternative lifecycle and backup retention policies, and conditional potential savings.
- **Home:** Executive cost metrics, trends, service breakdown, department budget status, data-source disclosure and Floci connectivity.

## Architecture and data flow

The platform is a modular Python application. Streamlit pages handle interaction; reusable domain services handle pricing, infrastructure, estimates, comparisons, simulation and cost governance. The shared entry point dynamically registers Home and all page files with `st.Page` and `st.navigation`.

```text
User / browser
  |
  +-- Streamlit app.py and pages/
        |
        +-- M1 Pricing Explorer ------> finops/pricing/ ----> Floci API
        |                                      |             (localhost:4566)
        |                                      +--> Catalogue / Spot caches
        |                                      +--> Reference-rate dataset
        |
        +-- M3 Infrastructure Builder -> saved scenario (local JSON)
        |                                     |
        +-- M4 Cost Estimator <---------------+--- pricing resolver (M1)
        |           |
        |           +--> historical estimate + pricing snapshot
        |                         |
        +-- M5 Pricing Comparison <+--- comparable workload / Spot pricing
        |
        +-- M6 / M10 / M12 ----------> shared simulation pricing adapter (M1)
        |
        +-- M7 Cost Optimizer -------> rightsizing and scaling calculations
        |                               + separate synthetic inventory
        |                                   |
        +-- M2 Cost Explorer ----------> billing dataset / Floci Cost Explorer
        +-- M9 Budgets ----------------> budget evaluation / Floci Budgets
        +-- M11 Allocation ------------> tag audit / Floci Tagging API
        +-- M13 Storage & Backup ------> lifecycle / retention model
        |                                   |
        +-- M8 Reports + Home ----------> shared executive-summary builder
                                            + billing and budget breakdowns
                                            + M7 scaled savings
                                            + M11 tag audit
                                            + M13 storage/backup savings
```

M4 consumes the scenarios saved by M3. M5 compares an immutable historical M4 estimate, rather than silently substituting a newly retrieved baseline. M6, M10 and M12 reuse the shared M1 resolver for Floci EC2 hourly rates when API pricing is selected. M7 uses a separate synthetic inventory with explicit illustrative rates; it does not automatically optimize an M4 scenario. Chen's cost client reuses the local endpoint, region and emulator credential constants from the shared pricing package. M8 and Home call the same executive-summary builder. M8 draws on M7's default plan, scales non-storage/backup savings to its modeled compute expenditure, and adds separate M13 storage and backup projections. The default M7 S3 and backup recommendations are excluded from that report calculation to reduce overlap. M9 and M11 have separate interactive inputs; their session edits are not automatically carried into the report. M4/M5 saved estimates are not direct inputs to M8. These distinct inventories and proportional projections require scope alignment before asserting organization-wide savings.

## Getting started

### Prerequisites

- Python 3 with a virtual environment. The verified Windows environment used Python 3.14.6.
- Docker Desktop or Docker Engine with Docker Compose.
- Git and a web browser.
- An available local TCP port 4566 for Floci and 8501 for Streamlit.

No production AWS credentials are required. The application uses emulator-only credentials and local endpoints.

### 1. Obtain the project

Clone the team repository if you have access, then check out the shared integration branch. If you already have the repository locally, use that copy instead of recloning.

```powershell
git clone https://github.com/AMYZHANG0102/Cloud-FinOps-Platform.git
cd Cloud-FinOps-Platform
git switch develop
```

### 2. Set up the Python environment (first run)

Run commands from the repository root. Reuse an existing working `.venv` rather than recreating it.

```powershell
python -m venv .venv
& ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt
& ".\.venv\Scripts\python.exe" -m pip check
```

The declared requirements are boto3, fpdf2, requests and Streamlit. Pandas is also used by the application (available through Streamlit's dependencies in the verified environment). The supplied requirements specify minimum versions, not a frozen lockfile. For regression testing, install pytest separately as shown in [Testing and verification](#testing-and-verification).

On macOS/Linux, use `python3 -m venv .venv` and replace the Windows virtual-environment interpreter with `./.venv/bin/python`.

### 3. Start Floci

Ensure Docker is running.

```powershell
docker compose up -d
docker compose ps
```

Alternatively, the repository's startup helper starts Compose and checks the endpoint:

```powershell
& ".\.venv\Scripts\python.exe" start_floci.py
```

Floci listens on `http://127.0.0.1:4566` (the startup helper now uses the explicit loopback address). Verify that the `finops-floci` container is healthy before using live pricing. The Compose service uses the `floci/floci:latest` image and a persistent named volume. The catalogue is limited and may differ between emulator versions.

### 4. Launch the application

```powershell
& ".\.venv\Scripts\python.exe" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
```

Open [http://127.0.0.1:8501](http://127.0.0.1:8501). The executive Home page shows expenditure trends, potential savings, the demo budget and departmental budget status. The sidebar shows the Floci connection status and provides Home plus the thirteen module pages. Check the data-source caption: Home attempts the Floci Cost Explorer API when online and falls back to simulated billing if no usable result is available.

Stop Streamlit with Ctrl+C. To stop Floci without deleting its saved volume:

```powershell
docker compose down
```

Do not use `docker compose down -v` unless you intentionally want to remove the emulator's stored data.

## Using the platform

| Dashboard | Basic workflow |
|---|---|
| Home | Inspect monthly/annualized expenditure, potential savings, data source and department budget status; use the sidebar to navigate. |
| Pricing Explorer (M1) | Select catalogue, supplementary reference or Spot pricing; configure filters; retrieve and inspect rates; export CSV. |
| Cost Explorer (M2) | Select Floci-first or simulated billing, filter services/regions, compare months, and export the filtered billing CSV. |
| Infrastructure Builder (M3) | Create/select a scenario; configure EC2, EBS, S3, Lambda, DynamoDB or RDS groups; enter usage per resource; save. |
| Cost Estimator (M4) | Select a saved scenario and explicit pricing policy; generate an estimate; inspect costs and coverage; save history and/or export the complete billing breakdown. |
| Pricing Model Comparison (M5) | Select a saved M4 estimate and eligible EC2 or S3 resource; configure alternative model assumptions; generate and export a comparison. |
| Workload Simulator (M6) | Set EC2 configuration, pricing source, throughput and traffic levels; run simulation and compare fleet size and cost. |
| Cost Optimizer (M7) | Review synthetic inventory and assumptions; select cost-saving opportunities; inspect ranked recommendations, budget and aggregate savings. |
| Reports (M8) | Review the simulated management summary, cost and budget breakdowns and potential optimization savings; download CSV/PDF reports. |
| Budget Management (M9) | Select a departmental or final-demo budget baseline, auto-fill, apply budgets, evaluate thresholds and optionally create a local emulator budget. |
| Resource Utilization (M10) | Select observation duration, utilization target and pricing source; inspect utilization history and candidate rightsizing results. |
| Cost Allocation (M11) | Audit simulated/Floci tags, allocate spend by dimension, apply session tag overrides and export results. |
| Scaling Analysis (M12) | Set fixed/auto-scaling capacity, traffic periods and compute/load-balancer pricing assumptions; compare monthly costs and capacity adequacy. |
| Storage and Backup (M13) | Review access patterns and storage classes; select a policy, auto-fill and calculate lifecycle and retention savings. |

## Reproducible demonstration

Use the following saved configuration to demonstrate the M1 → M3 → M4 → M5 workflow. All resources are hypothetical, in `us-east-1`, with usage specified **per resource**.

Scenario name: **E-commerce Production**

| Resource group | Quantity | Configuration and expected monthly usage |
|---|---:|---|
| Web Servers | 3 | EC2 t3.micro, Linux, Shared tenancy, 730 running hours |
| Web Server Storage | 3 | EBS gp3, 100 GiB, 730 provisioned hours, 3,000 IOPS, 125 MiB/s |
| Application Object Storage | 1 | S3 Standard, 500 GB, 0 PUT, 0 GET, 0 GB outbound transfer |
| Request Processing | 1 | Lambda x86_64, on-demand, 2,000,000 invocations, 100 ms, 512 MB memory, 512 MB ephemeral storage |
| Application Database | 1 | DynamoDB Standard, on-demand, 10 GB, 1,000,000 read request units, 250,000 write request units |

Expected: five resource groups, nine total modeled resources and four distinct AWS service codes (EBS and EC2 both use AmazonEC2). A new scenario with five resource additions has revision 6.

### Estimation baseline

| Resource | Reference-enabled monthly cost (USD) |
|---|---:|
| EC2 | 22.78 |
| EBS | 24.00 |
| S3 | 11.50 |
| Lambda | 2.07 |
| DynamoDB | 2.78 |
| **Total** | **63.12** |

| Estimate policy | Status | Known monthly subtotal | Complete annual cost |
|---|---|---:|---:|
| Floci only | PARTIAL | $34.68 | Unavailable |
| Floci + supplementary reference pricing | COMPLETE within modeled scope | $63.12 | $757.49 |

Exact reference-enabled total: $63.12392 per month before display rounding. Complete modeled pricing is not equivalent to a comprehensive AWS invoice.

### EC2 pricing comparison

Choose the complete saved estimate and **Web Servers**. Compare equivalent usage of 2,190 instance-hours per month using the following illustrative assumptions:

- Reserved Instances: two reservations, $0.005/hour recurring rate, $12 upfront per reservation, 12-month term; one instance remains On-Demand.
- Savings Plan: $0.012/hour commitment, $0.006/hour discounted instance rate, 12-month term; uncovered usage remains On-Demand.
- Spot: Floci historical observation in us-east-1a (previously $0.0044/hour). Retrieve actual available emulator observations during the demo.

| Model | Monthly compute cost | Savings vs. On-Demand |
|---|---:|---:|
| On-Demand | $22.78 | Baseline |
| Reserved Instances | $16.89 | 25.83% |
| Savings Plan | $16.35 | 28.21% |
| Spot example | $9.64 | 57.69% |

For S3, compare the saved 500 GB Standard baseline ($11.50/month) with alternative storage classes using the explicitly hypothetical rates. The lower storage-only cost is not proof of suitability for production workloads.

The values above reproduce verified development data; current catalogue contents and Spot observations may differ. Saved runtime documents are not part of Git, so recreate the example on a fresh installation.

### Management savings target

The term project investigates a $5,000 monthly budget and at least 15% savings relative to the agreed original expenditure while preserving performance/availability. Distinguish a budget ceiling from actual spending.

M8 and the shared Home use a management-level summary. Reports explicitly use the deterministic simulated billing dataset (June–November 2026); Home may show a different result if Floci provides billing records. The financial calculation on the default simulated November baseline was independently reproduced from the merged source:

| Management metric | Value (USD unless indicated) |
|---|---:|
| Original monthly expenditure | $6,634.45 |
| Annualized original expenditure | $79,613.40 |
| Potential M7 savings (scaled to modeled organization compute) | $1,116.55 |
| Potential M13 storage savings | $19.21 |
| Potential M13 backup savings | $150.25 |
| Total potential monthly savings | $1,286.01 |
| Modeled reduction | 19.4% |
| Projected optimized monthly expenditure | $5,348.44 |
| Organization demo budget | $5,000.00 |
| Remaining amount above budget | $348.44 |

The modeled reduction exceeds 15%, but the projected expenditure remains above the $5,000 budget. The report's target flag measures the reduction percentage only. The team must still validate the scope and operational assumptions behind the projections, reduce expenditure further if the final budget must be met, and align the M9 $7,000 default departmental budget set with the separate $5,000 final-demo set. Select and apply the final-demo set in M9 when demonstrating it; changes are session-local and do not update Home/Reports automatically.

Amy's unscaled M7 example ($421.15 savings on a $1,497.95 inventory) and Nawaf's $63.12 estimate are distinct demonstrations; do not add them to the management summary. The management report excludes M7's S3 and backup items before adding M13 estimates, but direct resource identity and billing-scope reconciliation is still needed. The savings are potential projections, not observed savings or proof of unchanged performance/availability.

## Project structure

```text
Cloud-FinOps-Platform/
├── app.py                           # Executive homepage and shared navigation
├── demo-nawaf.md                    # Nawaf individual presentation guide
├── start_floci.py                   # Emulator startup/health helper
├── docker-compose.yml
├── requirements.txt
├── data/pricing/reference_rates.json
├── finops/
│   ├── config.py                    # Shared runtime settings
│   ├── pricing/                     # M1 services and pricing contracts
│   ├── infrastructure/              # M3 models, validation, persistence
│   ├── estimation/                  # M4 components, engine, history
│   ├── comparison/                  # M5 compute/storage comparisons
│   ├── simulation/                  # M6/M12 workload, scaling, pricing
│   ├── utilization/                 # M10 utilization and rightsizing
│   ├── optimization/                # M7 recommendations and synthetic inventory
│   └── cost/                        # M2/M8/M9/M11/M13 billing, governance and reporting
├── pages/
│   ├── 01_Pricing_Explorer.py
│   ├── 02_Cost_Explorer.py
│   ├── 03_Infrastructure_Builder.py
│   ├── 04_Cost_Estimator.py
│   ├── 05_Pricing_Model_Comparison.py
│   ├── 06_Workload_Simulator.py
│   ├── 07_Cost_Optimizer.py
│   ├── 08_Reports.py
│   ├── 09_Budget_Management.py
│   ├── 10_Resource_Utilization.py
│   ├── 11_Cost_Allocation.py
│   ├── 12_Scaling_Analysis.py
│   └── 13_Storage_and_Backup.py
├── docs/                            # Architecture and module documentation
├── tests/                           # Combined unittest and pytest regression suite
└── .finops-runtime/                 # Generated, local-only runtime files
```

## Testing and verification

Run the full suite using pytest in the project virtual environment. The prior unittest runner cannot discover Chen’s five standalone pytest test functions. Install pytest once if it is not already available:

```powershell
& ".\.venv\Scripts\python.exe" -m pip install pytest
& ".\.venv\Scripts\python.exe" -B -m pytest tests -q -p no:cacheprovider
```

**Verified on December 17, 2026 (INT.4 — complete team integration):**

| Check | Result |
|---|---|
| Shared branch | develop |
| Commit | 6616007 |
| Prior published baseline | 404 tests |
| Added Amy tests | 42 tests |
| Added Chen tests | 5 tests |
| Combined regression suite | 451 passed in 54.08 seconds |
| Subtests | 271 passed (additional checks within tests) |
| Module dashboard count | 13 |
| Failures / errors | 0 / 0 |
| Python dependency check | PASS |
| Floci container | Healthy |
| Working tree | Only the README and individual demo guide pending publication |

Verified environment: Python 3.14.6, boto3 1.44.12, botocore 1.44.12, Streamlit 1.67.0, requests 2.34.2, pandas 3.1.1, fpdf2 2.9.0 and pytest 9.2.0.

The combined suite includes pricing, financial calculation, validation, persistence, dashboard, simulation/optimization, billing analytics, budget, tag allocation, lifecycle and reporting/export tests. Streamlit's bare-mode ScriptRunContext and deprecated `use_container_width` warnings occurred without failures. Missing boto3/botocore/Streamlit import errors usually indicate that the wrong Python interpreter was selected; confirm the `.venv` interpreter before editing application code.

Manual browser acceptance for Nawaf's four modules was previously reported during individual development. All 451 automated tests pass after the integrations; full browser acceptance across the new Home and thirteen module pages remains pending. Passing tests do not independently establish malformed-export handling, scope alignment or all custom-input edge cases.

## Pricing and financial conventions

- All monetary examples use USD; an average billing month uses 730 hours, an annual projection uses 12 identical months.
- Catalogue records and Spot observations are retrieved from local Floci, not the production AWS pricing API.
- Supplementary reference data in `data/pricing/reference_rates.json` has source links, verification dates and coverage limitations. It is used only when enabled and permitted by the resolver.
- Reserved Instance, Savings Plan and alternative S3 rates in M5 are illustrative assumptions, not official offers. Amy's manual simulation and optimization rates are also illustrative.
- The M1/M4/M5 financial foundation uses Decimal precision and rounds for presentation. Charts and Chen’s billing/governance calculations use floating-point values and rounded projections.
- Quantities are applied once; usage is specified per resource. Blank/unknown usage and unavailable rates must not be treated as zero.
- Complete estimates refer only to the explicitly modeled components. API errors, missing pricing and uncovered tiers are reported rather than silently priced as zero.
- Different purchasing alternatives are compared for equivalent scoped consumption. Each infrastructure projection represents an independent replacement, not simultaneous changes.
- EBS and Lambda included allowances are limited to the modeled components. Account-wide free tiers, taxes, support fees, many networking/request charges and other unmapped billing items are not comprehensively included.

## Persistence and security

By default, local data resides beneath the Git-ignored `.finops-runtime/` directory:

| Location | Purpose |
|---|---|
| `.finops-runtime/pricing/` | Catalogue and Spot cache documents |
| `.finops-runtime/scenarios/` | Saved hypothetical infrastructure scenarios |
| `.finops-runtime/estimates/` | Saved historical cost estimates |
| `.finops-runtime/snapshots/` | Immutable pricing evidence associated with estimates |

Scenario revisions and atomic individual file replacement protect saved documents within a single application process. Estimate snapshots are checksummed relative to saved estimates. This is an integrity check, not authentication; independent processes and multi-document atomic database transactions are not supported. M5 comparisons are session-based and exportable rather than separately persisted. Chen’s simulated billing inventory is generated deterministically in code; M9 budget and M11 tag edits are session-based, with optional operations on the local emulator. M13 models policies without deleting actual backups.

Do not commit local runtime state, virtual environments, credentials, secret files or generated source dumps. The Compose port currently binds to all interfaces; use a trusted local environment and review network exposure before deploying beyond the classroom setup. Streamlit is launched bound to loopback.

## Limitations and next steps

1. Complete integrated browser acceptance across Home and all thirteen dashboards. Confirm the historical estimate workflow, filters, form submissions, charts and downloaded reports.
2. Reconcile the $5,000 final budget and 15% reduction target against the same resource inventory and billing period; validate performance/availability assumptions. The current simulated executive projection is still $348.44 above budget.
3. Correct M8 CSV serialization: values formatted with thousands separators currently split into extra fields. The PDF export's automated signature check passes, but its rendered layout and contents still need manual review.
4. Review M13 per-row savings: cost increases are currently clamped to zero in modeled savings fields. Review report aggregation for signed savings and shared billing scope.
5. Clearly label the Floci Cost Explorer adapter's default region attribution and M11 estimated costs; API probe success is not evidence of complete production billing coverage. M9/M11 session changes are not automatically reflected in Home/Reports.
6. Improve sample datasets, final screenshots and management-report/presentation material. Coordinate dependency pinning, direct pandas declaration, pytest test requirements and Streamlit compatibility cleanup with the team.
7. Respect limited emulator coverage, unknown costs, commitment and Spot risk, archive retrieval/retention restrictions and modeled capacity assumptions. No actual performance or availability guarantee has been established.

The identified issues are recorded for final integration validation. No source-code fix is implied by this documentation update.

## Documentation

- [Pricing module architecture](docs/PRICING_MODULE_ARCHITECTURE.md)
- [Floci pricing capabilities](docs/FLOCI_PRICING_CAPABILITIES.md)
- [M1 — Pricing Explorer](docs/M1_PRICING_EXPLORER.md)
- [M3 — Infrastructure Builder](docs/M3_INFRASTRUCTURE_BUILDER.md)
- [M4 — Cost Estimator](docs/M4_COST_ESTIMATOR.md)
- [M5 — Pricing Model Comparison](docs/M5_PRICING_MODEL_COMPARISON.md)
- [Nawaf's individual demonstration guide](demo-nawaf.md) — place the accompanying guide in the repository root alongside this README.

This application is an academic FinOps decision-support prototype. It does not provision resources, execute real optimization actions, or represent an authoritative cloud invoice.
