<!-- coderabbit-ai-generated:v1 -->

# TARA

Personal AI Intelligence System · Beyond Intelligence. Beyond Limits.

Phase 0 provides a local hardware check and a starting Ollama model recommendation. Chat, voice, tools and the desktop interface come in later phases.

## Windows 11 setup

1. Install [Python 3.12](https://www.python.org/downloads/windows/) (Python 3.11 or newer is required). Enable the Python launcher when installing, and open a new PowerShell window. Check with `py -3.12 --version`; replace `3.12` below with your installed version if needed.
2. In PowerShell, open the TARA project folder and run:

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe main.py --check
   ```

   Calling the virtual environment's Python directly avoids changing PowerShell's execution policy. The check prints the CPU, total RAM, any detected NVIDIA GPU and VRAM, the recommended starting model, and the model selected in `config.yaml`.
<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:272ddaf8dd54c9f59da39951a8552807692b63b7c4b521c8507d9a9cd68394cf -->

3. Choose a model: keep the configured `qwen2.5:3b`, or adopt the hardware check's recommendation. For example, 16 GiB RAM without a detected NVIDIA GPU recommends `qwen2.5:1.5b`. To adopt it, set `model.name` in `config.yaml` to that tag and use the same tag in **both** Ollama commands below. The checker does not change your configuration.
4. Install [Ollama for Windows](https://docs.ollama.com/windows) and start it. The following commands use the default model; substitute your chosen tag if different:

<!-- /coderabbit-ai-generated:v1 -->

   ```powershell
   ollama pull qwen2.5:3b
   ollama run qwen2.5:3b "Reply with one short greeting."
   ```

   The first command downloads the model from the internet. The second prompt is processed locally by Ollama. If you change `model.name` in `config.yaml`, substitute that same model name in both commands. Nothing in the Phase 0 checker downloads, starts, or verifies Ollama.

## Acceptance test

`main.py --check` should print your actual hardware, a recommendation, and the configured model. On the intended Ryzen 7 / RTX 3050 6 GB laptop with 16 GB RAM, the expected recommendation is `qwen2.5:3b`. The Ollama command should print a model-generated greeting. A successful hardware check alone does not establish that the model is installed or can respond. Recommendations use total memory, not current free memory; context size, driver overhead, and other applications affect fit and speed.

Run the local checks with:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Troubleshooting

- **`py` or Python is not found:** reinstall Python with the launcher enabled, then restart PowerShell. If you installed a different Python version, use its version in the `py` command.
- **PowerShell blocks activation:** the commands above use the environment's Python directly; activation and execution-policy changes are unnecessary.
- **GPU information is unavailable:** install or update the NVIDIA driver and check `nvidia-smi` in PowerShell. If the command is missing from `PATH`, add its installed directory or consult NVIDIA's driver documentation. Detection falling back to CPU is not proof that no GPU exists; non-NVIDIA GPUs are not detected by this checker. Ollama may run on CPU, more slowly.
- **Model does not fit or runs slowly:** close GPU-heavy applications, reduce the model context in Ollama, or try `qwen2.5:1.5b` and update `config.yaml`. The check is an estimate, not a VRAM fit test.
- **Ollama is not found or cannot connect:** restart PowerShell after installation, confirm Ollama is running, and follow its [Windows guide](https://docs.ollama.com/windows). Model pulls require network access and enough disk space; the default 3B model is listed at about 1.9 GB on the [Ollama model page](https://ollama.com/library/qwen2.5:3b).
- **Long paths or access errors:** use a short writable folder such as `C:\TARA`, rather than a protected system directory. VS Code can open that folder without administrator privileges.
- **WebView2 and audio:** these are not needed in Phase 0. Later UI and voice phases will check WebView2, audio devices and drivers when those features are implemented.

Configuration lives in `config.yaml`; future secrets belong in a local `.env`, which is ignored by Git. The included `.env.example` contains no credentials. Data stored under `data/` is also ignored.
