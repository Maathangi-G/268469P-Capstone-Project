# AgriFlight AI

Capstone project (Master's in Data Science and AI, G. Maathangi, 268469P):
**Agri-Flight AI - decision support for agricultural drone-operation planning.**

> **Release v1.0.0** (development stages 1-9). A Python package (`src/agriflight/`), command-line
> scripts and a local Streamlit dashboard that:
> - check and summarise drone-operation records (data readiness);
> - measure fleet utilisation, weather flyability and plan-vs-actual slip;
> - predict whether a planned flight will be late (time-ordered evaluation against baselines);
> - build draft schedules with a rule-based baseline and an OR-Tools CP-SAT optimizer, and compare
>   them with the recorded November 2026 month.
>
> Schedules are drafts, not dispatch authorisation. **No optimisation advantage, travel saving or cost
> saving is claimed:** where CP-SAT found a schedule, it returned the rule baseline's plan. See
> [docs/scheduling_real_month.md](docs/scheduling_real_month.md).

## Data modes and data in this repository

| Data | Where | Used by |
| --- | --- | --- |
| **Synthetic demonstration** (default app mode) | `data/sample/demo_operations.csv`, hand-written, entirely synthetic | Overview, Data Explorer, Data Quality tabs |
| **Fictional scheduling scenarios** | `examples/scheduling_demo/`, `examples/scheduling_comparison/` | Scheduling baseline tab, `run_schedule.py`, `compare_schedulers.py` |
| **Anonymised shareable dataset** (public) | `data/shareable/` (codes only, coordinates at 1 decimal place at most, distances rounded to 5 km) and the November 2026 scenarios in `data/shareable/scenarios/` | Fleet & weather tab, `run_utilisation.py`, `run_prediction.py`, `evaluate_november.py` |
| **Private operational dataset** (not public) | Outside the repository, located at run time through `AGRIFLIGHT_DATA_DIR` | Private-mode views and the private EDA; needs the company's permission |

## Privacy warning

This is a public repository. **Never commit company data**: raw workbooks, the private dataset package,
exports, screenshots of real records, or any file with real farm, client, pilot, coordinate or cost
information. The only data published here are the synthetic and fictional files above and the
anonymised derivative in `data/shareable/`, which is built only by `scripts/build_shareable_dataset.py`
(see [data/shareable/README.md](data/shareable/README.md)). `.gitignore` blocks common private paths,
but it does not protect files that are already tracked: always review `git status` and
`git diff --cached`.

The dashboard reads uploaded CSVs in memory only and never writes them to disk. It listens on
`localhost` only.

## Installation

Developed and tested on Windows 11 with Python 3.14.7 (the package declares Python 3.10+). From the
repository root:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1                 # macOS / Linux: source .venv/bin/activate
python -m pip install --upgrade pip==26.3
python -m pip install -r requirements.txt     # exact versions used for the published results
python -m pip install -e ".[app,dev,optimizer,ml]"
python -m pip check
```

`requirements.txt` pins every dependency. The extras in `pyproject.toml` are `app` (Streamlit), `dev`
(pytest), `optimizer` (OR-Tools), `ml` (scikit-learn) and `utilisation` (openpyxl, only for the
private workbook).

**Windows note:** Streamlit's package contains deeply nested files. If `pip install` fails with a
long-path error, clone the repository to a shorter folder (for example `C:\dev\agriflight`) or enable
Windows long-path support, then reinstall.

## Reproduce the results

[docs/reproducibility.md](docs/reproducibility.md) lists the environment, every seed and solver
setting, the exact commands, their run times and the expected headline numbers. In short:

```powershell
python -m pytest                                   # test suite (fictional fixtures only)
python scripts/run_utilisation.py --shareable-dir data/shareable `
    --assumptions examples/utilisation/assumptions_example.json --output-dir <folder outside the repo>
python scripts/run_prediction.py                   # writes reports/prediction/
python scripts/evaluate_november.py --time-limit 300 --week-limit 60 --month-cap 1200 --seed 42 --workers 1
streamlit run app/app.py
```

## Run the dashboard

```powershell
streamlit run app/app.py
```

Open <http://localhost:8501>. Tabs:
- **Overview**, **Data Explorer**, **Data Quality**: the synthetic demo (or an uploaded CSV in the demo
  schema). The demo intentionally contains 7 quality issues, so validation is expected to **fail**.
- **Scheduling baseline**: fictional scenario; rule baseline and the optional CP-SAT comparison.
- **Fleet & weather**: utilisation, flyable days, plan-vs-actual, late-flight prediction results and the
  November 2026 comparison, from `data/shareable/` and the result files in `reports/` once the scripts
  have been run.
- **Project Status**: what is implemented, pending, undecided and not claimed.

### Private operational dataset mode (local only)

```powershell
$env:AGRIFLIGHT_DATA_DIR = (Resolve-Path "..\Dataset\AgriFlight_Integrated_v0_2").Path
streamlit run app/app.py
```

The app still opens in synthetic mode; choose **Data mode -> Private operational dataset** in the
sidebar. If the variable is missing or wrong, the app shows an error rather than substitute data. Do
not put the path in a committed file. The private EDA (`python scripts/run_eda.py`) writes only to
`..\Analysis_Private\`. See [docs/operational_dataset.md](docs/operational_dataset.md) and
[docs/eda_methodology.md](docs/eda_methodology.md).

## Implemented and not claimed

| Area | Status |
| --- | --- |
| Synthetic demo data, loader, validator, summaries | Implemented, tested |
| Private-mode read-only integration (18 tables), EDA, coverage-target feasibility | Implemented; tested with fictional fixtures; results private |
| Coverage prediction (daily hectares) | Blocked: no verified daily-hectare targets; historical-mean baseline implemented but not fitted |
| Anonymised shareable dataset | Implemented; published in `data/shareable/` |
| Utilisation, flyability, plan-vs-actual | Implemented; run on the shareable data |
| Late-flight prediction | Implemented; evaluated on the shareable data only |
| Rule-based baseline and CP-SAT optimizer | Implemented; fictional scenarios and the anonymised November 2026 scenario |
| Fleet & weather dashboard tab | Implemented |
| Completed-service ledger, cadence evaluation, overnight/multi-day scheduling, cost analysis | Not implemented: business rules and cost rates unconfirmed |

## Repository layout

```
app/                       Streamlit UI (presentation only): app.py and per-tab views
src/agriflight/data/       Demonstration schema, loader, validator
src/agriflight/services/   Summaries, project status, Fleet & weather service
src/agriflight/operational/  Private-package contract, loader, checks, summaries, EDA
src/agriflight/baselines/  Guarded historical-mean baseline
src/agriflight/utilisation/  Fleet utilisation, weather flyability, plan-vs-actual
src/agriflight/prediction/   Late-flight features, evaluation, checks
src/agriflight/scheduling/   Contracts, rule baseline, CP-SAT optimizer, checker, costs, month evaluation
src/agriflight/shareable.py  Anonymisation rules for data/shareable
scripts/                   Command-line runs (EDA, utilisation, prediction, scheduling)
data/sample/               Synthetic demonstration data
data/shareable/            Anonymised shareable dataset and November 2026 scenarios
examples/                  Fictional scenarios and assumption files
tests/                     pytest suite (fictional fixtures; headless app smoke tests)
docs/                      Methods, results, checkpoint notes, AI assistance log
requirements.txt           Pinned environment
```

## Documentation

- [docs/reproducibility.md](docs/reproducibility.md): environment, seeds, commands, expected numbers
- [docs/architecture.md](docs/architecture.md): components and data flow
- [docs/data_contract.md](docs/data_contract.md): synthetic demonstration schema
- [docs/operational_dataset.md](docs/operational_dataset.md), [docs/eda_methodology.md](docs/eda_methodology.md): private mode
- [docs/utilisation_analysis.md](docs/utilisation_analysis.md): utilisation and plan-vs-actual
- [docs/late_flight_prediction.md](docs/late_flight_prediction.md): late-flight prediction
- [docs/scheduling_baseline.md](docs/scheduling_baseline.md), [docs/scheduling_optimizer.md](docs/scheduling_optimizer.md): schedulers on fictional scenarios
- [docs/scheduling_real_month.md](docs/scheduling_real_month.md): November 2026 evaluation
- [docs/technical_checkpoint.md](docs/technical_checkpoint.md): milestone record
- [docs/ai_assistance_log.md](docs/ai_assistance_log.md): AI assistance and student actions
