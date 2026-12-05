# Fix Before Paste - Repair Lab Simulation

Terminating discrete-event simulation of a device repair lab (one day, minutes 0-480). Group project for the Simulation course. Submission: Sunday 10.01.2027, as a Colab notebook.

Method: Spec-Driven Development (Understand, Specify, Design, Implement, Validate, Analyze, Document). No stage starts before the group approves the previous gate.

## Folders

| Folder | Contents | Tasks | State |
| --- | --- | --- | --- |
| `00_management` | `PROJECT_PLAN.md`, `ASSUMPTIONS.md`, `DECISIONS.md`, `OPEN_QUESTIONS.md` | T0 | Plan written |
| `01_specification` | `SYSTEM_SPECIFICATION.md`, `REQUIREMENTS.md` | T1 | Not started |
| `02_data_and_fitting` | `DATA_ANALYSIS.md` (distribution fitting for the two Excel sheets) | T2 | Not started |
| `03_sampling` | `SAMPLING_METHODS.md` (derivations and validation) | T3 | Not started |
| `04_design` | `CLASS_DESIGN.md`, `EVENT_SPECIFICATION.md`, `diagrams/` (class diagrams as PNG), `diagram_sources/` (sources and scripts that generate them) | T4, T5 | T4 written, T5 not started |
| `05_implementation` | `src/` for the engine, stations, finance module and alternatives | T6-T9, T13 | Not started |
| `06_verification` | `TEST_PLAN.md` | T10 | Not started |
| `07_experiments` | `ALTERNATIVES.md`, `KPI_DEFINITIONS.md`, `EXPERIMENT_DESIGN.md`, `results/` | T11, T12, T14-T16 | Not started |
| `08_report_and_presentation` | Final Colab notebook and presentation | T17-T20 | Not started |
| `diagrams` | `project_diagrams.html`: interactive project structure, workflow and system process flow (open in a browser) | - | Draft |
| `data` | Input data (`samples_for_simulation.xlsx`) | T2 | Waiting for the file |

Task owners, reviewers, dates and gates are in `00_management/PROJECT_PLAN.md`. The detailed task cards (goal, steps, deliverables, defense questions) are kept in the shared Claude Docs document.

## Conventions

- Report text is in Hebrew (RTL). Code comments, variable names and class names are in English only.
- Sampling inside the simulation comes only from `random.random()`, using the course algorithms.
- Every deliverable file starts with its owner, reviewer and task, and keeps a status line.

## Diagrams

The interactive version (zoom, expand and collapse, click for details) is `diagrams/project_diagrams.html`. Download it and open it in a browser. The images below are snapshots of it.

### Project diagrams

**1. Project structure**

![Project structure](diagrams/project_structure.png)

**2. Project workflow: tasks, owners, gates and timeline**

![Project workflow](diagrams/project_workflow.png)

**3. Simulated system process flow**

![System process flow](diagrams/project_system_flow.png)

### Class design diagrams (T4)

Sources and the scripts that generate them are in `04_design/diagram_sources`.

**Overview of class names**

![Overview of class names](04_design/diagrams/1_overview_class_names.png)

**Part A: engine**

![Part A engine](04_design/diagrams/2_part_A_engine.png)

**Part B: resources and entities**

![Part B resources and entities](04_design/diagrams/3_part_B_resources_entities.png)

**Part C: events**

![Part C events](04_design/diagrams/4_part_C_events.png)
