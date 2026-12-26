*For both: read before choosing, adding or comparing open-weight models. It names no models on purpose: shortlist your own and measure them.*

# Choosing and comparing open-weight models

## Shortlist for a machine

Check each candidate against all of these, and write the answers in the plan.

1. **Fit.** Weights plus the KV cache at the context you need plus the engine's buffers, with headroom, must fit in the GPU memory you have. See [sizing](architecture.md#sizing-a-machine-rules-of-thumb).
2. **Quantization.** Pick the highest-quality quantization that fits. Lower bits fit more and can change answers, so compare on your own tasks.
3. **Context.** Take what your tasks need, not the maximum. Longer context costs memory and speed.
4. **Engine support.** Your engine's pinned version must support the architecture, the chat template and, if you need them, tool calls and structured output.
5. **Mixture of experts.** The total parameter count decides fit; the active count mostly decides speed.
6. **Source.** Use the maker's own repository, and record the revision and sha256.
7. **Licence.** See below.

## Licences

- **Check each model's own licence before use.** Open weights are not all open for every use.
- Many allow personal and commercial use. Some forbid commercial use, or allow research only. Some add a use policy, or conditions above a size of user base.
- A quantized or converted copy carries the original model's licence. Check the original.
- **Record the licence** for every model file in the machine's `inventory/nodes/<node>/models.json`: the licence name or [SPDX id](https://spdx.org/licenses/), its URL, what it allows (`personal-and-commercial`, `personal-only`, `research-only` or `unclear`), and any use policy.
- Treat `unclear` as not allowed for business use until the owner decides.
- The [model card](https://huggingface.co/docs/hub/model-cards) is the maker's claim. Your measurements are yours. Keep them apart.

## Comparing models fairly

A comparison is a plan like any other: written, approved, leased and recorded.

1. **Fix the rules before the run.** Write down the tasks, the pass mark, the limits, the budget and what the result will decide. Commit the plan and get it approved. If you change a rule after seeing results, that is a new plan and a new run.
2. **Test every model on the same tasks.** Use a fixed set with known answers and automatic checks, from public or synthetic data. Make the set hard enough to separate the candidates: a test every model passes tells you nothing.
3. **Use each maker's recommended settings**, such as temperature, and set them in every request so no engine default changes the result.
4. **Compare each model with your current default on the same tasks.** Count an unfinished task as not solved. Call a candidate better only if it solves clearly more of the same tasks, by a margin you set before the run, for example at least 3 more out of 30. With only a few tasks, small differences are noise: report the counts, not a verdict.
5. **Set a pass mark first, then compare speed.** A model passes if it solves at least the mark, for example 24 of 30 tasks, chosen before the run. Among the models that pass, compare the median time per task. Report the results side by side; do not merge them into one score.
6. **Keep failed runs.** Give every model the same time limit per task. If a run breaks for a reason outside the model, such as a server error, mark it void, keep the record, and repeat it if the budget allows.
7. **Give a budget and a hard stop.** The owner approves the total GPU time. Stop at the end, even mid-run.
8. **A comparison does not change what is served.** The result goes to the owner. Serving a new model is a separate plan and decision.

### Keep the conditions equal

- The same engine, context size and hardware for every model. If one model needs a different engine, report its result as model plus engine.
- Note when each model was last used. A model waking from idle looks like a slow model. Time warm runs, and time cold loads separately.
- Run nothing else heavy on the machine during a comparison. If something else ran, record when, and mark the runs it overlapped as disturbed.
- Repeat runs, and report the median and the range.

### What to record

For each run: the plan, the machine, the engine and its version, the model file and its sha256, quantization, context, the settings used, the task set, UTC start and end, and every result, failures and timeouts included.
