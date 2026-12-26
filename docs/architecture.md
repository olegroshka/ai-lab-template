*For both: read before T0-04 (roles) and before proposing any part of the stack. The options are options, not requirements.*

# Architecture: the reference pattern

## The shape

```text
 people and agents on any machine you allow
 ┌───────────────┐  ┌───────────────┐  ┌───────────────────┐
 │  chat app in  │  │  coding CLI   │  │  optional tools   │
 │ browser/phone │  │  in terminal  │  │ speech, OCR, more │
 └───────┬───────┘  └───────┬───────┘  └─────────┬─────────┘
         └──────────────────┼────────────────────┘
                            │  private overlay network only
                            ▼
              ┌───────────────────────────┐
              │ gateway machine           │
              │  gateway: aliases, keys   │
              │  chat app, optional tools │
              └─────┬──────────┬──────────┘
                    │ overlay  │ overlay
         ┌──────────▼──┐  ┌────▼────────┐  ┌──────────────┐
         │ machine A   │  │ machine B   │  │ machine C    │
         │ model server│  │ model server│  │ client only  │
         │ on loopback │  │ on loopback │  │              │
         └─────────────┘  └─────────────┘  └──────────────┘

 the paid subscription: your usual frontier agent, for the hardest work;
 usually also your coding agents, whose sessions run in the provider's cloud
```

## The rules of the pattern

1. **Each machine serves models only on loopback**, behind its own model server. Prefer one that loads a model on the first request and unloads it when idle, so no GPU is held when nobody is working.
2. **Only the gateway faces your devices**, and only over the private overlay. Each serving machine accepts connections from the gateway machine alone, through a small forwarder or the overlay's own serve feature (Tailscale Serve, for example) that carries them to loopback. The overlay's access rules and the model server's key both enforce this.
3. **Nothing is exposed to the internet.** No port forwarding, no public tunnels, no public sharing links.
4. **Every client uses the gateway**, with its own key, so you can revoke one device without touching the others.
5. **No fallback.** If a machine is off, its models fail with a clear error. Nothing silently switches to another model or provider.
6. **The paid subscription stays for the hardest work.** It usually also runs the coordinator and node agents, in the provider's cloud: what they read goes to the provider. The cluster's own inference stays local, so private content goes only to local models, and to an agent only if that agent runs on a local model through the gateway.

## The parts, with common open-source options

Pick one per part, in a plan, after measuring. Check each project's licence and current documentation.

| Part | What it must do | Options |
|---|---|---|
| Model server or router | OpenAI-compatible API, loopback bind, API key, load on demand, unload when idle | [llama.cpp](https://github.com/ggml-org/llama.cpp) `llama-server`, [llama-swap](https://github.com/mostlygeek/llama-swap), [Ollama](https://ollama.com), [LM Studio](https://lmstudio.ai), [vLLM](https://docs.vllm.ai), [SGLang](https://github.com/sgl-project/sglang), [MLX LM](https://github.com/ml-explore/mlx-lm) on Apple silicon |
| Gateway | one URL, one alias per model entry, per-client keys, routing to each machine, clear errors, no fallback | [LiteLLM](https://docs.litellm.ai) proxy; or direct endpoints with no gateway, as a baseline |
| Private overlay | encrypted links between your devices, per-device revocation, no open ports | [Tailscale](https://tailscale.com/kb), [Headscale](https://github.com/juanfont/headscale) (self-hosted control), [WireGuard](https://www.wireguard.com) |
| Chat app | runs on the gateway machine, talks only to the gateway, closed sign-up, works on a phone | [Open WebUI](https://docs.openwebui.com), [LibreChat](https://www.librechat.ai); or [Jan](https://jan.ai) as a desktop app |
| Coding CLI | custom OpenAI-compatible provider, permission prompts, works in a repository | [OpenCode](https://opencode.ai), [Aider](https://aider.chat), [Continue](https://www.continue.dev) in an editor |
| Browser assistant (optional) | a side panel that reads the current page and talks to your endpoint | [Page Assist](https://github.com/n4ze3m/page-assist), or another browser extension that accepts an OpenAI-compatible or local endpoint |
| Coding agents on a local model (optional) | node agents whose sessions stay in the house, for work that must not leave it | a coding CLI from the row above, pointed at the gateway once a capable model is served |
| Speech to text (optional) | local transcription behind the gateway | [whisper.cpp](https://github.com/ggml-org/whisper.cpp), [faster-whisper](https://github.com/SYSTRAN/faster-whisper) |
| Text to speech (optional) | local voices | [Piper](https://github.com/rhasspy/piper) |
| OCR (optional) | text from scans and images | [Tesseract](https://github.com/tesseract-ocr/tesseract), [OCRmyPDF](https://github.com/ocrmypdf/OCRmyPDF), or a vision-language model on your model server |
| Web search (optional) | self-hosted search for agents, with every request logged | [SearXNG](https://docs.searxng.org) behind a tool server using [MCP](https://modelcontextprotocol.io) |
| Shared memory (optional) | notes that agents on every machine can search, redacted before storage | plain Markdown notes in this repository; or a small search service on the gateway machine, offered to agents as a tool |

## Giving machines roles

- **The gateway machine** is the one that is on most and runs Linux or another server-friendly OS. A machine without a GPU can do it.
- **The largest GPU** serves the model you use most.
- **A second GPU** serves a different model, so the two can run at the same time. With an engine that swaps models, loading another on the same GPU usually unloads the first.
- **A laptop** can serve a small, fast model when it is plugged in, or be a client only.
- **The coordinator** runs on the machine you sit at, which is on whenever agents work.

Record the roles in a decision (task T0-04), and keep the actual addresses and keys in `.local/`.

## Naming model entries

Give each gateway entry a name that says where it runs and what it is, for example `<node>-<model>-<size>`. If you serve one model in more than one way, such as with two context sizes, add what differs. A name never promises more than the entry really has.

## Sizing a machine: rules of thumb

- **GPU memory decides what fits.** A model needs room for its weights, its KV cache and the engine's buffers, with headroom left over. Count the whole card, because the desktop and other apps use it too.
- **Quantization trades quality for fit.** Fewer bits per weight make the file smaller, and can change answers. Measure on your own tasks.
- **Memory bandwidth decides speed.** Each generated token reads the active weights, so a card with faster memory writes faster. A mixture-of-experts model reads only its active experts per token, but all its weights must still fit somewhere.
- **Spilling to system RAM works, but slowly.** Speed then depends on RAM bandwidth, which is much lower than GPU memory bandwidth.
- **The KV cache grows with context**, and with every parallel request the server allows. Estimate it from the model's documentation, then measure it.
- **Reading a long prompt takes time** before the first word, and output slows as the context grows. Set client timeouts longer than the longest prompt takes to read.
- **GPUs in different machines do not add up** to one big GPU. Splitting one model across machines over a network is slow. Prefer one model per machine.
- **Laptops throttle** under long loads and on battery. Plan short jobs for them.
- **Disk matters too.** Model files are large. Keep them on a fast local disk with room to spare, outside this repository.

Every figure you rely on comes from a measurement on your machine, recorded under `inventory/nodes/<node>/`.
