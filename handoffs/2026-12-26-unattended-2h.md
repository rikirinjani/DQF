# Unattended queue — 2026-12-26, ~2 hours

**Started 2026-12-26T04:45:21+07:00. Stop STARTING new items at 06:25 (1h40).**
User: "prep unattended work for 2hours. also push it". The push is done
(`fe06e98..d98bc3a`, in sync). Read as: queue and run two hours of work that
needs no decision from the user.

## Standing rules in force
1. Heavy runs on the Mac (Tailscale (address in the private notes), `~/agent-work/dqf`,
   `./.venv/bin/python`). `.local` does NOT resolve. Not a git checkout.
2. Data changes go PROPOSED → explicit approval → separate apply commit.
   **Nothing is applied, committed or pushed in this run.**
3. Mac guide rule 3: ask before downloading anything. **No DailyMed fetch.**
4. No Agent/Workflow delegation. No questions mid-run — anything needing a
   decision goes under HELD in the proposal file.
5. Records after each item: QMS, pm1-trace, MemPalace, crashlog, retrace.
6. Lactation is OUT: the user has passed over it three times.

## Queue
- [ ] **A. Hepatic T2 — 5 drugs, bare `safe` from the October batch.**
      dulaglutide, irbesartan, liraglutide, olmesartan, valsartan.
      These are classifier rule **H3** output ("no dose adjustment"), the rule
      that missed a severe restriction in the same section for esomeprazole AND
      dapagliflozin in the mapped-11 batch. Highest-yield remaining set.
      → `label_sourcing_hepatic_T2_PROPOSED.json`
- [ ] **B. Hepatic T3 — 34 drugs, bare caution/contraindicated.** Do the
      `caution` ones first: a `caution` hiding a severe restriction is
      under-restrictive (a drug stays ranked that should be excluded), whereas a
      wrong `contraindicated` is only over-restrictive. Batch as it goes.
- [ ] **C. Measure whatever A/B propose.** In-memory arm swap on the Mac
      (`tools-unversioned/griddiff_hep11.py` is the template), ALL FOUR hepatic
      levels, both routes, list every score that RISES. Assert no arm returns
      `unsupported` and buckets are not all one value — two dead probes in two
      days.
- [ ] **D. Options paper for the `server.py:308/:765` chain (30 min cap).**
      Census of stored hepatic values, 2-3 candidate penalty tables, measured
      effect of each. **Do not edit `api/server.py` in either tree** — monkeypatch
      or patch a copy outside `~/agent-work/dqf`. The penalty per value is the
      user's call; this only lays out the options.
- [ ] **E. Write `fetch_label_safety.py` and leave the command ready, UNRUN.**
      32 drugs have no raw text at all, which is the whole of the remaining
      hepatic/pregnancy/lactation gap. Template:
      `rag-queries/curation/fetch_a1c_labels.py` (DailyMed v2, LOINC section
      codes, brand-first search, explicit NO_US_LABEL gaps). No 12k cap, and
      keep the A1c fetcher's combination-product check. Several of the 32 are
      OTC/foreign-only and will be genuine gaps.
- [ ] **F. If time remains: the 7 on-disk pregnancy drugs** with a bare PLLR
      code, including the PLLR-boilerplate artifact set.

## Facts established at the start of this run
- The number reconciliation: I told the user **77** hepatic cells were not
  label-tagged. Today's filter says **82**. Both are right about different sets —
  77/76 counts non-null bare cells, 82 includes the **6 None** cells. Like for
  like it is **76** now, rabeprazole having gained a suffix.
- **T1 (never-read, text on disk) is EMPTY.** Every remaining bare hepatic cell
  with raw text was in the October batch of 54. The four PPIs were the only
  never-read ones and that pool is exhausted.
- 49 bare non-null hepatic cells have raw text; 39 after excluding the 14 mapped
  drugs already read.
- Scripts rescued from the scratchpad into `tools-unversioned/` (untracked):
  `run_gate2.py`, `griddiff_hep11.py`, `hep_mildmod.py`, `scoped_check.py`.
  The Mac already lost the `griddiff.py` its older pin comments cite.

## Traps to not repeat
- Probe is dead unless proven live: objective ids are `glycemic_control_a1c` and
  `erosive_esophagitis_healing`; `eligibility.evaluate(drug, objective, patient)`
  returns a **tuple**. Print the status beside the verdict, always.
- `read_bytes().decode()` keeps `\r\n`; an anchor written with `\n` matches 0.
- `apply_label_safety.py` drops the file's trailing newline, and needs
  `{"proposed": null}`, never a bare `null`.
- Put any file mutation INSIDE the `try`. Better: swap `server.drugs` in memory.
- Use existing vocabulary only. `caution - effect may be increased (label)` means
  warfarin's INR, not hepatic exposure.

## On stopping
Confirm local and Mac LF shas for `api/` and the suites equal HEAD, confirm
`git status` shows only untracked files, write the records, call `wrap_up` once.

---

## OUTCOME — written 2026-12-26 06:18 +07:00

Ran 04:45:21 → 05:28 (43 min; an earlier line here said 06:18, which was my arithmetic error).
**Nothing applied, committed or pushed.** All six queue items done;
item F grew into two files once the pregnancy cells turned out to hide a gate defect.

| item | result |
|---|---|
| A. Hepatic T2 (5 drugs) | `label_sourcing_hepatic_T2_PROPOSED.json` — 3 proposals, 1 confirmed, 1 held |
| B. Hepatic T3 (34 drugs) | `label_sourcing_hepatic_T3_REVIEWED.json` — 0 proposals, 22 confirmed, 2 held, 10 not adjudicable |
| C. Measure T2 | invisible to both pinned surfaces; numbers in the T2 file |
| D. Options paper | `hepatic_scoring_chain_OPTIONS.json` — A/B/C, all three give the same 704-hash |
| E. Harvester | `fetch_label_safety.py` — written, parser-tested, **UNRUN**; command in its docstring |
| F. Pregnancy on-disk 7 | `label_sourcing_pregnancy_ondisk7_PROPOSED.json` — 2 proposals, 1 confirmed, 4 held |
| F′. (unplanned) | `pregnancy_first_trimester_DEFECT.json` — a gate change the above uncovered |

### Stop condition — checked
- `git status`: untracked only; nothing modified or staged.
- `api/drugs.json`, `api/server.py`, `api/eligibility.py`, `test_indication_gate.py`: local
  LF shas **== HEAD**, and the Mac's **== local == HEAD**.
- `test_indication_gate`: **68 passed**.
- Downloads performed: **0**. `api/` edited in either tree: **no**.
- Records: QMS `VER-2026-12-26-DQF-UNATTENDED-2H-039`, pm1-trace, MemPalace note,
  `crashlog --complete` rc=0, `retrace` trace-clean. Memory: one note added
  (`reading-a-dqf-label`), one corrected (`label-suffix-is-not-provenance`).

### Scripts rescued from the scratchpad
`tools-unversioned/` now holds `run_gate2.py`, `griddiff_hep11.py`, `hep_mildmod.py`,
`scoped_check.py`, `measure_T2.py`, `measure_preg.py`, `measure_tri.py`, `measure_tri2.py`,
`chain_options.py`, and `outputs/` with every measurement JSON. The scratchpad is cleared on
reboot and the `griddiff.py` cited by older pin comments is already gone from the Mac.

### Next item, deliberately not started
The **29 drugs carrying `insufficient human data (label)`** were counted but never examined.
The PLLR boilerplate artifact lives in that set and is still unquantified. It is on-disk,
propose-only, and needs no download — the right next task. I stopped rather than start a
ninth thing with the records still unwritten.
