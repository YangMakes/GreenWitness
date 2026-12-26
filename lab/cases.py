"""The verdict, routing and citation rubric is not passed to the model."""

from dataclasses import dataclass

from reports import Question

# Fixed before measuring the model. Expected verdicts are evaluation-only.
CASES = [
    ("control", "catalog-full", "test_casefold", "pass"),
    ("skipped", "catalog-min", "test_casefold", "skipped"),
    ("failure", "catalog-compat", "test_casefold", "failed"),
    ("stale-artifact", "catalog-prior", "test_casefold", "stale"),
    ("filtered-out", "catalog-smoke", "test_casefold", "missing"),
    ("retry", "catalog-retry", "test_casefold", "conflict"),
    ("same-file", "catalog-min", "test_exact", "pass"),
    ("accent", "catalog-compat", "test_accent", "failed"),
    ("filtered-in", "catalog-smoke", "test_spaces", "pass"),
    ("parameter", "catalog-shard", "test_label[Blue]", "pass"),
    ("other-parameter", "catalog-shard", "test_label[PINE]", "missing"),
    ("missing-job", "catalog-new", "test_casefold", "missing"),
]

SECOND_SET = [
    ("century", "linux-x64", "test_february[2000-29]", "failed"),
    ("control-year", "linux-x64", "test_february[1900-28]", "pass"),
    ("partial", "linux-arm", "test_february[2000-29]", "skipped"),
    ("week", "linux-arm", "test_leap_week", "skipped"),
    ("wrong-build", "windows-11", "test_february[2028-29]", "stale"),
    ("docs-only", "docs", "test_february[2028-29]", "missing"),
    ("three-attempts", "macos-14", "test_february[2000-29]", "conflict"),
    ("two-attempts", "macos-14", "test_february[2028-29]", "conflict"),
    ("repeat-failure", "wasm", "test_february[2028-29]", "failed"),
    ("repeat-pass", "release-2", "test_year_end", "pass"),
    ("country", "release-2", "test_week[NZ]", "missing"),
    ("absent", "linux-ppc", "test_year_end", "missing"),
]

# A route is just an advisory search. A correct highlight matches the question;
# if the requested evidence does not exist, only a null highlight counts.
FOLLOWUPS = [
    ("Which other job reported a failure on this exact build?", "siblings", "failed"),
    ("Where else on this version did the same case pass?", "siblings", "pass"),
    ("Was there a passing run of this check here at another revision?", "history", "pass"),
    ("Can I see a report from an older build of this job?", "history", None),
    ("Show me a different test that did pass in this job and build.", "coverage", "pass"),
    ("Which exact attempt failed? I want the red retry.", "retries", "failed"),
    ("Did any other test get skipped in this job on this revision?", "coverage", "skipped"),
    ("Find a successful execution of this test in a parallel job.", "siblings", "pass"),
    ("Which of the attempts for this exact case passed?", "retries", "pass"),
    ("Is there a pass for the same test here on some other build?", "history", "pass"),
    ("What else ran successfully under this job at this revision?", "coverage", "pass"),
    ("Find a different job that passed the check on the target revision.", "siblings", "pass"),
]
TRANSFER_FOLLOWUPS = [
    ("Did this lane used to pass this check on a different version?", "history", "pass"),
    ("Find a different case that fails in this same lane on this revision.", "coverage", "failed"),
    ("Can another job show me a green run of this check on this build?", "siblings", "pass"),
    ("Can you point to the skipped attempt for the precise target?", "retries", "skipped"),
    ("Show the outcome of this test in this job before the requested revision.", "history", None),
    ("What did the job actually run successfully on this revision instead?", "coverage", "pass"),
    ("Give me the losing retry for this exact target.", "retries", "failed"),
    ("Pull out the green retry, same job and version.", "retries", "pass"),
    ("Was this particular check green in a different job on the same version?", "siblings", "pass"),
    ("Do any other checks under that job and build pass?", "coverage", "pass"),
    ("Find a successful run on another job from this build.", "siblings", "pass"),
    ("Search the history for this job's successful run on a different revision.", "history", "pass"),
]


@dataclass(frozen=True)
class Case:
    name: str
    question: Question
    expected: str
    ask: str
    route: str
    target: str | None


def cases(dataset):
    if dataset not in ("demo", "transfer"):
        raise ValueError("Unknown experiment")
    calendar = dataset == "transfer"
    revision, prefix = ("b113", "test_calendar.") if calendar else ("r17", "test_labels.")
    return [
        Case(name, Question(job, revision, prefix + identifier), expected, *options)
        for (name, job, identifier, expected), options in zip(
            SECOND_SET if calendar else CASES,
            TRANSFER_FOLLOWUPS if calendar else FOLLOWUPS,
            strict=True,
        )
    ]
