# UNT forecast and preparation workflow

## Scope

The forecast covers the Mathematics and Informatics profile subjects, each
scored from 0 to 50. Their sum is a profile score from 0 to 100. It is not the
total UNT score or an admission decision. Official outcomes in the application
are student-reported and have not been independently verified.

## Training and evaluation

Use a complete approved application dataset export. The export is pseudonymous
and must be handled as personal data. Keep datasets and model reports outside
the repository. The exporter currently caps results at 1,000 sittings, and the
training command refuses a capped export.

From the backend directory, run the following commands with local file paths:

    python -m scripts.train_ent_forecast dataset.json --model forecast.json --report evaluation.json
    python -m scripts.evaluate_ent_forecast later-dataset.json forecast.json --report monitoring.json

Training excludes records without a full mock score. It splits by ordered
unique sitting dates into training, selection, calibration and test periods.
Students appearing in more than one period are excluded from all periods.
Minimum per-subject counts are 20, 8, 10 and 10 respectively. These are
execution guards, not evidence that a cohort is large enough for reliable
estimation.

The candidates are the latest mock, the mean of the last three mocks and
ridge regression with regularization values 1, 10 and 100. Selection uses
validation MAE. The selected ridge candidate is refitted on training and
validation data. Scaling and missing-value handling are fitted on those data
only. The calibration period supplies absolute residual quantiles for nominal
90% intervals. A separate paired residual quantile is used for the profile
sum. The test period reports MAE, RMSE, signed bias, the share of errors of at
least 10 points, interval coverage and width. It also reports baseline and
ridge comparisons.

The later-cohort command evaluates a frozen model on dates after the original
evaluation period and reports standardized feature shifts. Check student
overlap separately before interpreting this as independent evaluation. No
coverage guarantee is made under changes in the student population or exam
forms. Self-reported labels and unreviewed mock forms can introduce bias.

## Application behavior

Set `ENT_FORECAST_MODEL_PATH` to the local path of a compatible model
artifact when an evaluated model is approved for use. Without one, the
application uses the latest full mock as an uncalibrated baseline. Missing
mock history produces no score. The dashboard displays the model interval only
when calibration residuals are available.

The student selects a time budget and optionally a profile target. The plan
prioritizes low observed topic accuracy, then topics needing a diagnostic
check. It divides the budget across up to four topics. Method summaries use
recorded active minutes and unseen follow-up questions. The displayed change
per hour compares the first and last checks for a topic and method when both
exist. Different question difficulty, prior knowledge and other study can
explain the change. It is not a causal estimate of official UNT points gained
per hour.

An optimal allocation, mock frequency and pass probability require further
validation. The current plan is a transparent heuristic and does not claim
those quantities. A target comparison is shown only against an available
profile interval. No admission probability is calculated.

## Verification status

Synthetic fixtures test the pipeline and point-in-time feature construction.
No real official-score cohort was available in this workspace. Report actual
held-out metrics, cohort size, label verification and limitations after an
approved pilot. Database and end-to-end deployment checks are still required.

## Isolated demonstration

From the backend directory, run:

    python -m scripts.demo_ent_forecast

The command creates `output/synthetic-forecast/synthetic-demo.html` and
synthetic JSON files. It generates fictional mock events, study sessions and
outcomes in memory, then exercises feature construction, training, holdout
evaluation, later-cohort monitoring and a sample study plan. It does not
connect to the application database. The model is marked
`synthetic_fixture_only` and the application will not load it. Demonstration
metrics cannot be used as evidence of real UNT prediction accuracy.
