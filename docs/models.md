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

## Sampling settings when serving

- **An unset value is not neutral.** An engine applies sampling defaults of its own wherever your preset sets no value. llama.cpp's `llama-server`, for example, [defaults](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) to temperature 0.8, top_k 40, top_p 0.95 and min_p 0.05. Check the defaults of your pinned version.
- **Set every value in each served preset, and write down why.** Start from the maker's model card for the mode you serve, and record the card's revision. Where you choose differently, give the reason.
- **Change a served preset only to improve it.** A comparison run with the makers' settings describes the models, not your served entries, so it doesn't show that switching to those settings helps. Compare the old and new settings on your own tasks first, or say plainly that the change is untested.

## Comparing models fairly

A comparison is a plan like any other: written, approved, leased and recorded.

1. **Fix the rules before the run.** Write down the tasks, the pass mark, the limits, the budget and what the result will decide. Commit the plan and get it approved. If you change a rule after seeing results, that is a new plan and a new run.
2. **Test every model on the same tasks.** Use a fixed set with known answers and automatic checks, from public or synthetic data. Make the set hard enough to separate the candidates: a test every model passes tells you nothing.
3. **Use each maker's recommended sampling** for the mode you test, thinking or not: temperature, top_p, top_k and min_p. Set all of them in every request, so no engine default changes the result. If the maker doesn't mention a filter, turn it off (top_k 0, min_p 0) and say that this is your reading. If the maker shows values only in examples, say that the result for that model is less certain.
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
