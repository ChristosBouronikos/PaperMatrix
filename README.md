<!--
Creator: Bouronikos Christos
Email: chrisbouronikos@gmail.com
Support development: https://paypal.me/christosbouronikos
-->

# PaperMatrix

**Local Research Paper Summarizer and Literature Matrix Builder** — by Bouronikos Christos

PaperMatrix is a local desktop app that turns a folder of research PDFs into a structured spreadsheet matrix. It extracts text, calls a local Ollama model to summarize each paper, and writes the results to CSV or Excel — no cloud, no subscriptions, no coding required.

## Support PaperMatrix

If this project saves you time, please consider supporting development:

[💙 Donate with PayPal](https://paypal.me/christosbouronikos) · [chrisbouronikos@gmail.com](mailto:chrisbouronikos@gmail.com)

---

## 1. What it creates

By default, PaperMatrix creates:

```
research_papers_matrix.csv      (plain text, works everywhere)
research_papers_matrix.xlsx     (formatted, recommended for reading)
```

Columns in the output (in order): **Year · Authors · Title · Abstract · Summary** · DOI · Journal · Methodology · Participants · Tools · Data analysis · Findings · References · Keywords · Date added

---

## 2. Requirements

| Requirement | Notes |
|---|---|
| macOS or Windows | Linux should also work via `run.sh` |
| **Python 3.11 or newer** | [python.org/downloads](https://www.python.org/downloads/) — check "Add Python to PATH" on Windows |
| **Ollama** | Installed automatically by the app on first use |
| Internet (first run only) | To download Ollama and the selected model |

---

## 3. How to download

1. Open the project on GitHub → click **Code** → **Download ZIP**
2. Unzip and open the `PaperMatrix` folder

---

## 4. How to run on Windows

### Option A — Double-click (simplest)

Double-click **`run_windows.bat`**

The script will:
1. Detect your Python installation (tries `py`, `python`, `python3`)
2. Tell you exactly where to download Python if it's missing
3. Create a private `.venv` folder the first time
4. Install all required packages automatically
5. Launch PaperMatrix

> **Tip:** If Windows shows "Windows protected your PC", click **More info → Run anyway**. This is normal for unsigned scripts.

### Option B — PowerShell

Right-click **`run_windows.ps1`** → **Run with PowerShell**

Or from any PowerShell terminal:

```powershell
powershell -ExecutionPolicy Bypass -File run_windows.ps1
```

> If you see a red "execution policy" error, use `run_windows.bat` instead — it avoids that restriction entirely.

### Python not found?

If the script says Python is not installed:

1. Go to [https://www.python.org/downloads/](https://www.python.org/downloads/)
2. Download **Python 3.11 or newer**
3. Run the installer — **check "Add Python to PATH"** before clicking Install
4. Re-run `run_windows.bat`

---

## 5. How to run on macOS

```bash
chmod +x run.sh
./run.sh
```

Or double-click `run.sh` in Finder (right-click → Open With → Terminal).

---

## 6. First-time Ollama setup (inside the app)

When PaperMatrix opens, go to the **⚙ Setup** tab:

1. Click **1) Install Ollama (once)** — opens an install terminal
2. Click **Check again** after installation completes
3. Click **2) Start Ollama** if the server shows as stopped
4. Go to the **Model** section → **3) Download selected model**
5. Click **Test selected model** to confirm everything works

---

## 7. Choosing a model

| Model | Speed | Quality | Notes |
|---|---|---|---|
| `gemma4:e2b` | ⚡ Fastest | Good | **Recommended** — works well on most computers |

Download a model once via **Download selected model** in the app.

**Model context** controls how much text the model sees at once. Default is **Standard (8k)** — a good balance of speed and quality. Higher settings use more RAM.

---

## 8. Processing PDFs

In the **⚙ Setup** tab:

1. Click **Select PDF files** or drag PDFs into the list
2. Click **Select output folder**
3. Choose output format (CSV / XLSX / both)
4. Select which columns to fill
5. Click **▶ Start Processing**

The app auto-switches to the **Processing** tab and shows per-file progress with an **ETA estimate**.

---

## 9. Duplicate handling

PaperMatrix checks duplicates by:
- Matching DOI
- Matching file hash (same exact file)
- Title similarity above 95%

Options: skip duplicates · ask before replacing · always update

---

## 10. Troubleshooting

| Problem | Fix |
|---|---|
| Python not found | Install from python.org — check "Add Python to PATH" |
| Ollama not installed | Click **1) Install Ollama (once)** in the Setup tab |
| Ollama not running | Click **2) Start Ollama** |
| Model not downloaded | Click **3) Download selected model** |
| Excel file locked | Close the file in Excel and try again |
| Processing times out | Switch to **Concise** summary length or **Minimal (4k)** context |
| A file fails | PaperMatrix logs the error, skips that file, and continues |

---

## 11. Privacy

PaperMatrix runs entirely locally. PDFs never leave your computer. The app communicates only with the local Ollama server at `http://localhost:11434`. Internet is only used when installing Ollama or downloading models.

---

## 12. Project structure

```
PaperMatrix/
├── papermatrix/           # Application source code
│   ├── core/              # PDF extraction, LLM analysis, spreadsheet output
│   └── ui/                # PySide6 interface panels
├── tests/                 # Test suite (pytest)
├── example/               # Example PDFs for testing
├── run.sh                 # macOS/Linux launcher
├── run_windows.bat        # Windows launcher (recommended)
├── run_windows.ps1        # Windows PowerShell launcher
└── requirements.txt       # Python dependencies
```
