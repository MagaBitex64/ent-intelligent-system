# UNT Math + Informatics research dataset (feature v1)

## Purpose

Build and evaluate forecasts of a student's official profile-subject UNT score
from information recorded before the sitting. This dataset is for diploma
research and model validation. It is not a production score guarantee.

## One row and prediction target

Each opted-in official sitting yields two rows: one for Mathematics and one
for Informatics. `target_score` is the student-reported official subject score
(0–50). The profile-pair label (0–100) can be reconstructed by summing the two
rows for the same pseudonym and sitting date. The application does not verify
these values with the NTC, so source quality must be checked before
interpreting evaluation metrics.

## Inclusion and exclusion

- The student must explicitly opt in to diploma research under the currently
  configured consent version; the consent must be unwithdrawn and unexpired.
- The result is self-reported, dated and linked to that student's own account
  only inside the source application.
- The JSON export contains a keyed HMAC pseudonym, not the account ID, name,
  email, raw question answers or study notes. The pseudonym is stable across
  sittings so repeated records can be grouped during validation. Treat it as
  pseudonymous personal data, not anonymous data.
- Only full submitted `infmat` attempts with `is_synthetic = false` may
  contribute mock features. The deterministic demo and seeded full forms are
  marked synthetic and excluded. Single-subject practice forms are excluded
  from this first version.
- A student's result is excluded after research consent is withdrawn, the
  consent version changes, or the configured consent validity date passes.

## Feature cutoff

`feature_cutoff_at` is midnight at the start of the official sitting date in
`Asia/Qyzylorda`. Events on the sitting date itself are excluded, even if they
may have occurred before the exam. This conservative boundary prevents
same-day post-exam information from leaking into the forecast.

## Feature groups

- **Mock history:** count of eligible full mocks; latest score; mean and
  population standard deviation over the most recent three; least-squares
  trend in points per mock over those same attempts.
- **Mock completeness and time:** latest proportion of answered questions;
  active elapsed time divided by actual allotted attempt time. Recorded
  proctoring absence periods are subtracted from elapsed time and are never
  treated as study minutes.
- **Topic, question format and difficulty:** latest-mock earned points divided
  by possible points, plus question exposure count, for official topic codes,
  question formats and A/B/C difficulty. Partial-credit awards are retained.
  Missing evidence is `null` accuracy and zero exposures, not a zero score.
- **Preparation:** active minutes and session count in the 30 days before the
  sitting, minutes by logged study method and topic, and correctness on
  follow-ups explicitly marked by the student as unseen questions.

## Leakage and validation rules

- Feature construction is point-in-time: all events must precede the cutoff.
- Keep all rows with one `student_pseudonym` in the same validation partition;
  otherwise repeated sittings leak learner-specific information across train
  and test sets.
- Prefer chronological holdout or rolling-origin validation. Fit scaling,
  imputation, regularization and any model selection only inside training
  folds. Reserve a later cohort for final evaluation and interval calibration.
- Compare candidates against the coefficient-free latest-full-mock baseline
  on the same official sittings. Report MAE, RMSE, signed bias, large-error
  rate, and interval coverage/width before claiming usefulness.
- Do not use demo seed rows, post-sitting activity, account identifiers, or
  self-reported exam data that has not been independently checked in claims
  about verified NTC outcomes.

## Current availability

The feature builder and admin-only JSON endpoint are implemented. No outcome
cohort is present in this workspace, the operator-specific consent values are
intentionally blank, and the database migration has not been applied here.
Therefore the exporter cannot currently be enabled and no model metrics are
available.
