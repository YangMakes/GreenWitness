# GreenWitness

**Can a passing row prove that a specific test ran?** Only when the job, revision and full test ID all match. This small CI assistant checks a JUnit catalog and answers a follow-up such as “What else ran in this job?” with a reference you can open.

[Open the interactive replay](https://yangmakes.github.io/GreenWitness/) · [Watch the 56-second local run](https://yangmakes.github.io/GreenWitness/assets/live.mp4) · [Read the walkthrough](docs/walkthrough.txt) · [See the Sentry captures](docs/evidence)

[![Three attempts of a leap-year test and two conflicting verdicts](docs/assets/poster.png)](https://yangmakes.github.io/GreenWitness/?suite=transfer&case=three-attempts)

## Try the smallest failure

In the [smoke report](artifacts/demo/run-5.xml) the runner selected two tests. Neither is `test_casefold`. Searching all eight reports by name returns **six** occurrences including a pass in [another job](artifacts/demo/run-1.xml). The first agent cites R1.3. The target was R5. A working search tool can give an agent enough evidence to make a confident, wrong claim.

Choose **Filtered test** to see the mismatch. Choose **Mixed retries** and reverse the row order to see a pass, a failure and a pass on one build. The final agent retains the conflict. **Wrong follow-up** shows an advisory search that still went wrong.

## Run it yourself

The [public replay](https://yangmakes.github.io/GreenWitness/) requires no account, local model or Sentry credentials. It reads the checked-in [ordered runs](docs/trials.json) and plays their recorded timings. Actual model execution is available locally. Python 3.12 and [uv](https://docs.astral.sh/uv/) were used for the measurements.

```sh
uv sync --frozen --extra test
.venv/bin/python -m pytest -q
.venv/bin/python lab/export.py --verify
.venv/bin/python lab/serve.py --static
```

Visit http://127.0.0.1:8686/ and stop the local server with Ctrl+C. The test suite checks both data sets against fresh pytest runs and independently reconstructs the public summary. Failures in the **inner fixture runs** are intentional inputs. The outer tests must all pass.

### Check reports without an LLM

```sh
.venv/bin/python lab/inspect_ci.py artifacts/demo \
  --job catalog-smoke --revision r17 --test test_labels.test_casefold
```

This returns `missing` and exits with code 1. Try `catalog-full` for a pass. Only the requested test's pass returns 0. Each report is a local XML file beside a [manifest](artifacts/demo/manifest.json) with a job and a revision. R5.2 means the second testcase in the fifth manifest entry. The identifier is the JUnit classname followed by a dot and the full testcase name, including any parameter suffix.

### Live model on Apple silicon

The pinned MLX weights are a separate download of about 2.3 GB. They are not bundled. This is the only preparation step that downloads the model.

```sh
uv sync --frozen --extra model --extra test
.venv/bin/hf download mlx-community/Qwen3-4B-Instruct-2507-4bit \
  --revision 50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b --local-dir private/model
.venv/bin/python lab/serve.py
```

Choose **Run Qwen** to execute both approaches, or type a follow-up in the local lab. The local server accepts only the bundled CI scenarios, is bound to loopback and sends no telemetry over the network. For your own trusted exports use the CLI.

```sh
.venv/bin/python lab/inspect_ci.py artifacts/demo \
  --job catalog-retry --revision r17 --test test_labels.test_casefold \
  --ask "Which attempt failed?" --details
```

### Trace a synthetic case in your Sentry project

By default even the experiment runner captures SDK envelopes in memory, then saves them next to the trial file. To opt into sending, put your own Sentry SaaS project DSN on a single line in the ignored file `private/sdk.dsn` and restrict the file permissions.

```sh
.venv/bin/python lab/run.py --scenario filtered-out retry --variant investigate \
  --order both --out artifacts/runs/my-first-run.jsonl --dsn-file private/sdk.dsn
```

Each output name must be new. Drop the last flag and its argument to work offline. The harness uses the [Sentry Python SDK's manual spans](https://docs.sentry.io/platforms/python/agent-tracing/manual-instrumentation/). Inspect Agent Activity in a trace. In Explore, filter by `gen_ai.operation.name:invoke_agent gw.batch:workbench`, group by `gw.variant` and `gw.dataset`, then filter a second count series with `gw.decision:pass !gw.expected:pass`. Tool spans carry scope and match counts. Chat spans carry actual tokenizer usage. We intentionally omit message bodies, report contents, model text and tool payloads.

### What changed

| Policy | What the model can do |
| --- | --- |
| `browse` | Select tools and a verdict in the same prompt. Five calls can be spent without a single valid tool request. |
| `staged` | Choose a tool first. A literal example can leak into its arguments. |
| `explicit` | Use the exact test ID. Other jobs and revisions can still enter the result. |
| `bound` | Read only the target attempts. An unsupported verdict or incomplete reference set causes an abstention. |
| `recover` | On rejection, compare all returned states and offer a second chance. This consumed more tokens and did not rescue the two conflicts. |
| `investigate` | The host fixes the verdict before the first model call. The model chooses one of four evidence searches and can highlight a returned row. |
| `rules` | Run the identical deterministic check without an agent or a follow-up. |

[Experiment plan](lab/PLAN.md) · [Questions and scoring rubric](lab/cases.py) · [Recorded metrics](docs/metrics.csv)

### Results and limits

| Suite, 12 questions in two row orders | Model verdict | Scoped search + guard | Evidence first | Rules only |
| --- | ---: | ---: | ---: | ---: |
| Unicode, correct / 24 | 14 | 22 | 24 | 24 |
| Unicode, false passes | 10 | 0 | 0 | 0 |
| Calendar, correct / 24 | 10 | 20 | 24 | 24 |
| Calendar, false passes | 11 | 0 | 0 | 0 |

The verdict logic is deterministic. Use it alone if you only need the check. The model's separate search and citation were right on **22/24** Unicode and **20/24** calendar trials. This is a small controlled experiment. The second suite changes the workload, and reversing row order is a sensitivity test. There are 24 distinct target questions across both suites.

The [public data](docs/trials.json) include 216 agent traces and 48 untraced rules-only runs. The first intake check found only 96 of the 216 expected traces. Five groups of 24 were run again with the same fixed protocol under `workbench`. The other four groups are tagged `evaluation`. The additional measurements preserved every action, reference, verdict and token count. Only one set of measurements per group appears here. The 216 trace IDs, decisions, expected labels, input and output counts, model calls and tool counts were reconciled against Sentry. The site shows only short ID prefixes. The demo video is a separate live run. Do not expect identical wall times on another run.

A trusted manifest states which revision and job produced a file. A malicious or mislabeled manifest, a truncated but well-formed file or a runner that masks failures can defeat that assumption. This reader supports the included pytest JUnit subset. A skip never counts as a pass. Unknown annotations and more than 16 attempts can trigger an unknown result. An advisory result may be irrelevant even with a valid ID. Search results are capped at 16 rows. No command runs on behalf of a model. A verdict applies only to the named test. It cannot certify an entire release.

## Credits

This entry was built and tested autonomously by OpenAI Codex for the account holder. This disclosure covers the code, experiments, replay, demo assembly and writing. The model under test is [Qwen3 4B Instruct 2507, MLX 4-bit](https://huggingface.co/mlx-community/Qwen3-4B-Instruct-2507-4bit). It was run locally.

Original code and synthetic fixtures use the [MIT license](LICENSE). Third-party tools, names, logos and Sentry UI screenshots retain their respective rights. Screenshots document this experiment. Local web fonts are Space Grotesk, Inter and IBM Plex Mono, distributed under the SIL Open Font License with their notices in [docs/assets](docs/assets/).
