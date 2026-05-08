<!--
Creator: Bouronikos Christos
Email: chrisbouronikos@gmail.com
Support development: https://paypal.me/christosbouronikos
-->

# PaperMatrix

**Local Research Paper Summarizer and Literature Matrix Builder** — by Bouronikos Christos

PaperMatrix is a free, offline desktop app that reads your research PDFs and automatically builds a structured spreadsheet — with summaries, methodology, findings, authors, DOI, and more — using a local AI model running on your own computer. No cloud. No subscriptions. No coding.

---

## 💙 Support PaperMatrix

If this tool saves you hours of reading and note-taking, consider supporting its development:

[Donate with PayPal](https://paypal.me/christosbouronikos) · [chrisbouronikos@gmail.com](mailto:chrisbouronikos@gmail.com)

---

## What it produces

For each PDF you add, PaperMatrix fills one row in a spreadsheet with:

| Column | What it contains |
|---|---|
| Year | Publication year |
| Authors | APA-style short author citation |
| Title | Full paper title |
| Abstract | Extracted abstract text |
| Summary | AI-generated detailed summary |
| DOI | Digital Object Identifier |
| Journal / Source | Journal name or conference |
| Methodology | Research methods used |
| Participants | Sample size and participant details |
| Tools / Instruments | Software, hardware, or instruments used |
| Data analysis methods | Statistical or analysis techniques |
| Main findings | Key results |
| Important references | Notable works cited in the paper |
| Keywords | Topic keywords |

---

## Requirements

- Windows 10/11 or macOS 12+
- Python 3.11 or newer *(installed once, guided below)*
- ~4 GB free disk space for the AI model
- Internet connection for the first setup only

---

---

# 🪟 Windows — Complete First-Time Setup Guide

---

## Step 1 — Download PaperMatrix

1. Go to the PaperMatrix GitHub page
2. Click the green **Code** button
3. Click **Download ZIP**
4. Once downloaded, **right-click the ZIP file** → **Extract All...**
5. Choose a location (e.g. your Desktop or Documents)
6. Open the extracted **PaperMatrix** folder

---

## Step 2 — Install Python (first time only)

PaperMatrix needs Python 3.11 or newer. If you already have it, skip to Step 3.

1. Go to **[https://www.python.org/downloads/](https://www.python.org/downloads/)**
2. Click **Download Python 3.x.x** (the big yellow button)
3. Run the downloaded installer
4. ⚠️ **IMPORTANT:** On the first screen, check the box that says **"Add Python to PATH"** before clicking Install

   ![Check "Add Python to PATH" during installation](https://www.python.org/static/img/python-logo.png)

5. Click **Install Now** and wait for it to finish
6. Click **Close**

---

## Step 3 — Launch PaperMatrix

1. Open the **PaperMatrix** folder
2. **Double-click `run_windows.bat`**

> If Windows shows a blue "Windows protected your PC" warning, click **More info** → **Run anyway**. This is normal for scripts that are not from the Microsoft Store.

The script will automatically:
- Check your Python version
- **Attempt to install Python 3.12** via `winget` if it is missing
- Create a private environment for the app
- Install all required Python packages
- Open the PaperMatrix window

> The **first launch** takes 1–2 minutes while packages install. Subsequent launches take a few seconds. If the script installs Python for you, you may need to close the window and run it again once to refresh your system.

---

## Step 4 — Install Ollama (first time only)

Ollama is the free tool that runs the AI model locally on your computer. PaperMatrix will prompt you to install it.

Inside the app, go to the **⚙ Setup** tab (it opens automatically):

1. Click **1) Install Ollama (once)**
   - A terminal window will open and run the Ollama installer
   - Wait for it to finish, then close that window

2. Click **Check again**
   - The app will confirm Ollama is installed

---

## Step 5 — Start Ollama

1. Click **2) Start Ollama**
   - This starts the Ollama background server
   - You will see the server status change to 🟢 **Running** in the bottom status bar

2. Click **Check again** to confirm

> Ollama needs to be running every time you use PaperMatrix. The app will remind you if it is not running when you try to process PDFs.

---

## Step 6 — Download the AI model (first time only)

PaperMatrix uses **gemma4:e2b** — a fast, lightweight model that works well on most computers.

1. In the **⚙ Setup** tab, find the **Model** section on the right side
2. Make sure **gemma4:e2b** is selected in the dropdown
3. Click **3) Download selected model**
   - A terminal window will show the download progress
   - The model is about 2–3 GB — this may take a few minutes depending on your connection
   - Wait for it to finish, then close the terminal

4. Click **Check installed models** to confirm it was downloaded
5. Click **Test selected model** to make sure it responds correctly

> You only need to download the model once. It stays on your computer.

---

## Step 7 — Add your PDFs

Still in the **⚙ Setup** tab, scroll to the bottom half of the window:

1. Click **1) Select PDF files** to pick one or more PDF files  
   — or — drag and drop PDFs directly into the list

2. Click **2) Select output folder** to choose where the spreadsheet will be saved
   - This is the folder where `research_papers_matrix.csv` or `.xlsx` will appear

---

## Step 8 — Configure output settings

In the **Settings** section (right side of the Setup tab):

| Setting | Recommendation |
|---|---|
| **Output format** | Choose **XLSX** for a nicely formatted spreadsheet, or **CSV** for compatibility |
| **Output filename** | Leave as default or type a custom name |
| **Duplicate behavior** | Choose **Skip if duplicate found** to avoid re-processing papers |
| **Summary length** | **Standard** is the best balance of speed and detail |
| **Model context** | Leave at **Standard (8k)** unless you have lots of RAM |
| **Columns to fill** | Check the columns you want. Year, Authors, Title, Abstract, and Summary are pre-selected |

---

## Step 9 — Start processing

1. Click **▶ Start Processing** (the green button at the bottom of the Setup tab)
2. The app automatically switches to the **⏳ Processing** tab
3. You will see:
   - A progress bar showing how many files are done
   - An **ETA estimate** showing how much time is left
   - A **speed indicator** (e.g. "~45s per paper")
   - A table with the status of each file (Waiting → Processing → Completed)

4. When all files are done, the app switches to the **📋 Results** tab automatically

---

## Step 10 — Open your results

In the **📋 Results** tab:

- Click **📁 Open Folder** to open the output folder in Explorer
- Click **📊 Open Excel** to open the `.xlsx` file directly
- Click **📄 Open CSV** to open the `.csv` file
- Click **💾 Export Log** to save a text log of the processing session

---

---

# 🍎 macOS — Setup Guide

---

## Step 1 — Download and unzip

1. Go to the PaperMatrix GitHub page → **Code** → **Download ZIP**
2. Double-click the ZIP to unzip it
3. Open the **PaperMatrix** folder

## Step 2 — Run the app

Open **Terminal**, drag the `PaperMatrix` folder into it, and run:

```bash
chmod +x run.sh
./run.sh
```

Or double-click `run.sh` in Finder (right-click → Open With → Terminal if macOS blocks it).

The script installs Python packages and opens the app automatically.

## Steps 3–10

Follow **Steps 4–10** from the Windows guide above — the app looks and works identically on macOS.

---

---

# ❓ Troubleshooting

| Problem | Solution |
|---|---|
| **"Python not found"** at launch | Install Python from python.org — make sure to check "Add Python to PATH" |
| **Windows protected your PC** warning | Click More info → Run anyway |
| **PowerShell execution error** | Use `run_windows.bat` instead of the `.ps1` file |
| **Ollama: Not installed** | Click **1) Install Ollama (once)** in the Setup tab |
| **Ollama: Not running** | Click **2) Start Ollama**, then **Check again** |
| **Model not downloaded** | Click **3) Download selected model** and wait for the download to complete |
| **Excel file is locked** | Close the file in Excel, then try again |
| **Processing is slow** | Switch Summary length to **Concise** and Model context to **Minimal (4k)** |
| **A file fails** | PaperMatrix logs the error, skips that file, and continues with the rest |
| **PDF has no text** | The PDF may be a scanned image — PaperMatrix works best with text-based PDFs |

---

# 📁 Project structure

```
PaperMatrix/
├── papermatrix/           # Application source code
│   ├── core/              # PDF extraction, LLM analysis, spreadsheet output
│   └── ui/                # PySide6 interface panels
├── tests/                 # Test suite (pytest)
├── example/               # Example PDFs for testing
├── run.sh                 # macOS/Linux launcher
├── run_windows.bat        # Windows launcher (recommended)
├── run_windows.ps1        # Windows PowerShell launcher (alternative)
└── requirements.txt       # Python package dependencies
```

---

# 🔒 Privacy

PaperMatrix runs entirely on your computer. Your PDFs are **never uploaded anywhere**. The app only communicates with the local Ollama server running at `http://localhost:11434`. Internet access is only needed when installing Ollama or downloading a model for the first time.
