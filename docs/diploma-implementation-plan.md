# Diploma implementation plan

## Product goal

Turn the existing school LMS/ENT codebase into the foundation for a diploma
system focused on the profile combination **Mathematics + Informatics**. Before
the official UNT, the system should estimate each subject score (0–50), the
combined profile score (0–100), show topic-level strengths and gaps, explain
prediction uncertainty, and recommend an individual preparation plan.

The product goal is a useful, empirically checked forecast of the student's
official profile-subject result. It is not a guarantee of an exact score. The
system must never describe a mock-only estimate as a validated forecast of the
official examination.

The scope excludes the other UNT subjects. `mathematics` means the 50-point
profile subject, not the mandatory `math_literacy` subject.

## Exam blueprint used by the product

The National Testing Center's 2026 specifications describe 40 questions and
50 points per profile subject, with 25 one-answer questions, 5 context
questions, 5 matching questions and 5 multiple-answer questions. They describe
the A/B/C difficulty proportions as 50/30/20. The current backend blueprint
already implements this structure for profile subjects.

Official content maps to use for question tagging:

- Mathematics: the 18 numbered topics in the NTC mathematics specification,
  covering numbers and transformations, equations and systems, inequalities,
  sequences, mathematical modeling/analysis, plane and solid geometry, and
  spatial vectors/transformations.
- Informatics: the 13 numbered topics in the NTC informatics specification,
  covering computer systems, information processes, computer thinking and
  Python, hardware/software, databases, information objects and web design.

The NTC specifications do not state a fixed number of questions per topic.
Topic weights must therefore come from validated official sample forms and
reviewed practice forms, not invented equal or hand-picked coefficients.

References:

- [NTC exam format](https://new.testcenter.kz/?lang=ru&page_id=15074)
- [NTC Mathematics specification (2026)](https://new.testcenter.kz/wp-content/uploads/2025/10/10_%D0%9C%D0%B0%D1%82%D0%B5%D0%BC%D0%B0%D1%82%D0%B8%D0%BA%D0%B0_%D1%80%D1%83%D1%81.pdf)
- [NTC Informatics specification (2026)](https://new.testcenter.kz/wp-content/uploads/2025/10/29_%D0%98%D0%BD%D1%84%D0%BE%D1%80%D0%BC%D0%B0%D1%82%D0%B8%D0%BA%D0%B0_%D1%80%D1%83%D1%81.pdf)
- Abdelrahman et al., [Knowledge Tracing: A Survey](https://dl.acm.org/doi/10.1145/3569576), ACM Computing Surveys (2022).
- Morsomme & Smirnov, [Conformal Prediction for Students' Grades](https://proceedings.mlr.press/v105/morsomme19a.html), PMLR (2019).
- Dunlosky et al., [Improving Students' Learning With Effective Learning Techniques](https://www.psychologicalscience.org/journals/pspi/1529100612453266/), Psychological Science in the Public Interest (2013).
- Kazakhstan [Law on Personal Data and Their Protection](https://old.adilet.zan.kz/eng/docs/Z1300000094), especially Articles 7–8 on purpose limitation and confirmable consent details.

## Work plan and status

Status values: `Implemented`, `In progress`, `Blocked on data`, `Planned`.

| ID | Status | Deliverable |
| --- | --- | --- |
| D1 | Implemented | Add the official Mathematics/Informatics topic taxonomy, let authors tag questions, freeze topic tags into each new attempt snapshot, and expose a student's own topic-level results from completed full `infmat` mock attempts. Clearly report untagged coverage and sparse samples. |
| D2 | Implemented | Add study-session records: subject/topic, active minutes, preparation method, material, task completion, and follow-up performance on new questions. Do not treat exam proctoring telemetry as study data. |
| D3 | In progress | Official-score collection is implemented. An approved, consented cohort linking pre-exam history to those labels is still required. |
| D4 | Implemented | Define leakage-safe features at a prediction cutoff and construct comparable mock-form features using topic, format, A/B/C level, partial points, recency, score trend, test completeness and time management. Exclude seed/demo results from training. |
| D5 | In progress | Training and comparison of latest-mock, recent-score and ridge models are implemented. Real outcome validation and any mastery/IRT comparison remain pending. |
| D6 | In progress | Residual interval calibration, subject and profile intervals, and evaluation metrics are implemented. Real coverage and error rates remain unmeasured. |
| D7 | In progress | The dashboard shows observed strengths and gaps and compares the profile interval with a selected target when available. No calibrated pass probability or admission guarantee is provided. |
| D8 | In progress | Show observed follow-up accuracy by method and descriptive change per active hour when two checks exist. Validated causal gains in official points remain unavailable. |
| D9 | In progress | Allocate a supplied time budget to observed weak topics or diagnostic topics. Gain-based optimization and calibrated mock frequency require evidence. |
| D10 | In progress | Add the preparation dashboard, sparse-data states and an offline later-cohort monitoring report. Operational validation and real-data documentation remain pending. |

## Data contract

### Assessment events

For every answered question retain the pseudonymous student key, attempt and
variant, immutable question snapshot/version, subject, official topic code,
question fingerprint, question type, A/B/C level, earned/max points, answer
timestamp, answer duration where captured, first/repeat exposure number and
whether the attempt was a complete timed form. Partial credit is normalized by
the question's actual maximum points.

### Study events

For each preparation session record subject/topic, method, material or activity,
active minutes, completed practice count and subsequent result on unseen or
parallel questions. Idle tab time is not active study time.

### Official outcome

For each official sitting record date, Mathematics score (0–50), Informatics
score (0–50), profile combination and a privacy-preserving link to pre-exam
attempt history. The feature cutoff must precede the sitting being predicted.
Official outcomes entered by a student are labeled `student_reported`, not
verified by the National Testing Center. Research inclusion requires separate
opt-in consent; personal analytics storage and research use are distinct
choices. Withdrawing research consent removes that person's rows from future
feature exports; withdrawing data collection also deletes their official
result rows.

## Candidate formulas and coefficient policy

For descriptive topic performance, use the earned fraction
`r_i = points_earned_i / max_points_i`. A transparent sparse-data estimate is:

`topic_rate = (kappa * prior_rate + sum(w_i * r_i)) / (kappa + sum(w_i))`.

The prior is learned from the training cohort for comparable subject/topic or
subject/format/difficulty data. `kappa` (prior strength) and any recency half-life
are selected inside rolling, time-ordered training validation; include a
no-recency candidate. Do not hard-code arbitrary recency weights. Official
question/point structure and A/B/C proportions are fixed blueprint inputs, not
model coefficients. Topic proportions are not fixed by NTC, so estimate them
from appropriately reviewed sample forms and represent test-form uncertainty.

This descriptive rate is not itself the official-score predictor. The real
target is the official score by profile subject. A candidate score model uses
only data available before the official sitting. Its benchmark is the latest
complete mock; candidates are compared on identical future sittings. If the
official-score cohort is not yet available, mock-to-mock backtesting is only a
development proxy and must be labeled as such.

The first code-level baseline is deliberately coefficient-free:
`estimated_subject_score = latest_completed_full_informatics_mathematics_mock_subject_score`;
`estimated_profile_score = estimated_mathematics + estimated_informatics`.
The dashboard also shows the observed min/max from up to the last three mocks,
clearly labeled as mock-to-mock spread rather than a confidence interval. This
is a reference baseline only. No pass probability is emitted until an exam
threshold is specified and probability calibration can be checked against
official outcomes.

For a nominal 90% interval, calibrate absolute or normalized residuals on a
separate time-later calibration cohort and use the empirical 90th-percentile
residual. Report both achieved coverage and interval width. Bounded scores
(0–50 per subject) do not by themselves bound forecast error; interval coverage
and large-error rates are required quality gates.

## Current repository baseline

- The existing app is a useful base, not the intended final school product.
- Attempt snapshots and per-question awarded/max points already exist.
- Profile Mathematics/Informatics question type, difficulty, and scoring rules
  exist; topic tags do not.
- The student result screen currently displays subject totals, not topic
  analytics.
- Seed scripts include synthetic/demo questions. Exclude them from any
  performance claim or training set.
- This workspace has no running local database available, so the amount and
  quality of real historical data has not been counted. No migration is run
  against a school or production database as part of this code change.

## Implementation log

### D1 — Topic analytics foundation

Current status: **Implemented; unit tests passed. Database and UI verification
remain pending**.

Scope for this work item: taxonomy source, safe question-topic assignment,
immutable snapshot support, student-only aggregate endpoint for completed full
`infmat` attempts, a student page that reports observed results and tag
coverage, and a clear sparse/untagged state. No real-UNT forecast or study-hour
claim is included in D1.

Delivered:

- Added 18 Mathematics and 13 Informatics topic codes from the 2026 NTC
  specifications in `backend/core/ent_topics.py`.
- Added the nullable `topic_code` column and a subject/topic index through the
  repository's journaled database migration mechanism. The migration has not
  been applied to a live database.
- Added topic selection to the question editor and backend subject/code
  validation. Existing questions may remain untagged until an author edits
  them; each newly created attempt snapshot freezes the topic code.
- Added `GET /ent-trial/my-topic-analytics` and the student analytics page.
  It scopes the query to the authenticated student's submitted, full
  Mathematics + Informatics attempts and uses the stored awarded/maximum
  points. It reports tagged coverage and per-topic sample counts.
- The UI and API label the metric as observed mock performance, not an
  official-UNT score forecast. Historical attempts without recoverable
  per-question scoring or topic tags are not inferred.

Verification: four topic-analytics unit tests passed. They cover taxonomy
ordering and subject separation, partial points and tag coverage, missing
history, and the latest-mock baseline. The aggregation was extracted into
`backend/core/topic_analytics.py` so it can be tested independently of the
HTTP route. Database integration, migration and UI verification remain
pending. No live database was used.

### D3 — Official outcomes and consented collection

Current status: **Collection workflow implemented; pilot data and operator
configuration pending**.

Delivered:

- Added student-only recording, listing, correction-by-upsert, and deletion of
  date-stamped Mathematics (0–50) and Informatics (0–50) outcomes. Records are
  explicitly marked as student-reported, not verified by NTC.
- Added a versioned consent receipt that snapshots the configured operator
  name/BIN, data scope and purposes, retention date, data location, third
  parties, cross-border transfer setting, public-dissemination setting, the
  student's name, and whether a legal representative gave consent.
- Split required personal analytics storage consent from optional research
  opt-in. Added separate withdrawal paths. A research withdrawal removes the
  student's records from future exports; a full data withdrawal deletes the
  official outcomes.
- Added configuration placeholders in `.env.example` and
  `.env.production.example`. Collection stays disabled until operator and
  retention/transfer details are configured. Research opt-in/export also
  needs a random secret of at least 32 characters.
- The school/operator must still review and complete the consent notice and
  confirm its actual data location, recipients, age/representative procedure,
  and retention policy before enabling collection. No personal results were
  entered as part of development.

Verification: `git diff --check` completed without reported whitespace errors.
No automated tests, build, or database migration were run in this work item;
there is no local database available in this workspace.

### D4 — Leakage-safe official-outcome features

Current status: **Implemented in the working tree; runtime verification
pending**.

Delivered:

- Added `backend/core/ent_dataset.py`, a versioned feature builder that emits
  one row per profile subject per official sitting. The target is the actual
  student-reported official score for that subject.
- The feature cutoff is midnight at the start of the sitting date in
  `Asia/Qyzylorda`; every mock, study session, and follow-up on or after that
  local date is excluded. The boundary is deliberately conservative to avoid
  same-day leakage.
- Features include mock count, latest and recent-three scores, recent spread,
  score trend, latest answered ratio, time-used ratio, topic/format/difficulty
  point accuracy and exposure counts. Time-used ratio subtracts recorded
  proctoring absence periods and divides by the actual allotted attempt time.
  Study features include last-30-day study minutes by
  method/topic and accuracy on explicitly marked unseen follow-up questions.
- Added `is_synthetic` to variants, marked deterministic demo/full seed forms
  synthetic, and excluded synthetic variants from cohort feature construction.
- Added the admin-only `GET /ent-trial/admin/diploma/dataset` JSON export.
  It includes only currently opted-in, non-expired records, caps at 1,000
  official sittings, applies keyed HMAC pseudonyms, and exports no names,
  emails, account IDs, raw study notes, or raw answers. Repeat sittings retain
  the same pseudonym so model validation can split by student. This is
  pseudonymized data, not anonymous data.
- Wrote the inclusion, feature and leakage rules in
  [`docs/diploma-dataset-card.md`](diploma-dataset-card.md).

Limitations: outcomes are self-reported; item-level elapsed time is not
captured by the current app; and this feature exporter has not run against a
database or cohort. No model is trained or performance claim is made in D4.

Verification: `git diff --check` completed without reported whitespace errors.
No automated tests, build, or database migration were run in this work item;
there is no local database available in this workspace.

### D2 — Study-session and follow-up records

Current status: **Implemented in the working tree; runtime verification pending**.

Delivered:

- Added journaled tables for a student's own Mathematics/Informatics study
  sessions and later follow-up checks. Database constraints bound durations,
  question counts, correct counts, subject, and method values.
- Added authenticated student endpoints to create a study record, list the
  student's latest 100 records with all-time minute totals, and attach
  subsequent checks. Follow-up scores are tied to the session owner; a check
  cannot be dated before its session.
- Added a student journal page with topic and study-method selection, active
  minutes, date, optional material note, and later correctness records. Each
  follow-up explicitly asks whether questions were new/unseen.
- Linked the journal from the mock-test list and topic analytics page.
- These entries are student-reported observational data. The interface does
  not claim that a method caused a score increase, and exam monitoring data is
  not used as study time.

Verification: `git diff --check` completed without reported whitespace errors.
No automated tests, build, or database migration were run in this work item;
there is no local database available in this workspace.

### D5 prototype — latest full mock baseline

The topic analytics API and page now expose a coefficient-free development
baseline: the latest submitted full `infmat` mock's Mathematics and Informatics
scores, their sum, and the observed score ranges from up to the latest three
full mocks. This is not a learned or officially calibrated model. D5 remains
blocked for model selection and performance claims until time-ordered,
consented official-score labels are available.

### D5-D10 implementation update

The training and evaluation pipeline, point-in-time inference, interval
calibration, preparation dashboard, descriptive method comparisons and
time-budgeted topic plan are implemented. See
[`diploma-forecast-runbook.md`](diploma-forecast-runbook.md) for the workflow,
assumptions and limitations. No real cohort was available and no model was
trained on official outcomes. The application falls back to the latest mock
when no compatible model is configured.

Verification: six forecast and planning unit tests passed using synthetic
fixtures. The frontend TypeScript check and production build passed. Database
integration and end-to-end deployment remain unverified. D8 and D9 do not establish causal
gains or an optimal schedule.

