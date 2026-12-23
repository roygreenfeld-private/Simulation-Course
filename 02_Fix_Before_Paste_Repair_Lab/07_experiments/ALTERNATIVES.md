# Improvement packages

Owner: S2 | Reviewer: S4 | Task: T12

Status: packages chosen (23.12.2026)

## The packages

Two packages are compared with the current state. Both follow the rules of the project
guidelines: at least two improvements, at most 900 per day, and at least one package that
includes fast mode (F).

| Package | Improvements | Cost per day | What changes |
|---|---|---|---|
| **ABC** | A: one more short-repair technician (240). B: one more complex-repair technician (300). C: a second quality inspector (220). | 760 | 3 technicians in each repair station and 2 inspectors. Failure probabilities and durations stay as in the current state. |
| **ACFG** | A (240), C (220), F: fast mode (150), G: technician training (180). | 790 | 3 short-repair technicians and 2 inspectors. Short repairs take 0.8 of the time, and the first-failure probability is 0.15 (short) and 0.10 (complex). |

F and G together do not add up: the guidelines fix the first-failure probability at 0.15 on the
short route and 0.10 on the complex one. The package cost is the sum of the single costs.

## Why these two

In the current state three stations are overloaded: quality check (load 1.92), short repair
(1.60) and complex repair (1.59). A load estimate of what each package can process gives about
52% of the arrivals for the current state, 94% for ABC and 88% for ACFG. This is a load
calculation, not a simulation result. The two packages share one more short-repair technician
and a second inspector, so the comparison is between one more complex-repair technician (ABC)
and fast mode with training (ACFG), for a difference of 30 in daily cost.

Not chosen: D (a queue of 12; with a second inspector its contribution is expected to be small),
E (a vehicle every 30 minutes; the shipment queue is short) and H (urgent customers first; it
does not add capacity and is not implemented).

## Who may be hurt

- **ABC:** no group is hurt directly. As the flow grows, the packing station (one worker, average
  load 0.87) may become the next bottleneck.
- **ACFG:** owners of projectors and cameras, since many of them use the complex route, which
  stays overloaded (load 1.50). On the short route the first failure rises from 0.12 to 0.15
  (training lowers it to 0.05, but fast mode raises it to 0.25; together they give 0.15), so more
  devices go back for a repeat repair.

## In the code

`07_experiments/packages.py` holds the table of all eight improvements and `CHOSEN_PACKAGES`.
A package is built as a modified copy of the base configuration, so the simulation itself is
the same for every alternative.
