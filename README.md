<!--
Creator: Bouronikos Christos
Email: chrisbouronikos@gmail.com
Support development: https://paypal.me/christosbouronikos
-->

# PaperMatrix

PaperMatrix is a local desktop app for building a research-paper literature matrix from PDF files.

Subtitle: **Local Research Paper Summarizer and Literature Matrix Builder**

## Support PaperMatrix

PaperMatrix is created by **Bouronikos Christos**. If this project saves you time or helps your research workflow, please consider supporting development with a donation:

[Donate with PayPal](https://paypal.me/christosbouronikos)

Contact: [chrisbouronikos@gmail.com](mailto:chrisbouronikos@gmail.com)

## 1. What PaperMatrix does

PaperMatrix lets you select or drag-and-drop research paper PDFs. It extracts text, asks a local Ollama model to summarize each paper, identifies important references, and writes the result into a spreadsheet-style matrix.

You do not need to write code or use the terminal manually after launching the app.

## 2. What it creates

By default, PaperMatrix creates this file inside the folder you select:

```text
research_papers_matrix.csv
```

It can also create or update:

```text
research_papers_matrix.xlsx
```

CSV is plain text and has no visual formatting. XLSX is recommended when you want readable wide rows, wrapped summaries, and better spacing.

## 3. Requirements

- macOS or Windows
- Python 3.11 or newer
- Ollama
- Enough disk space for Ollama models

The first run installs the Python packages listed in `requirements.txt`.

## 4. How to download from GitHub

1. Open the project page on GitHub.
2. Click **Code**.
3. Click **Download ZIP**.
4. Unzip the folder.
5. Open the `PaperMatrix` folder.

## 5. How to run on macOS

1. Open the `PaperMatrix` folder.
2. Double-click or run `run.sh`.
3. If macOS blocks the script, open Terminal in the folder and run:

```bash
chmod +x run.sh
./run.sh
```

The script creates a private `.venv` folder, installs dependencies, and opens the app.

## 6. How to run on Windows

1. Open the `PaperMatrix` folder.
2. Double-click `run_windows.bat`.

You can also use `run_windows.ps1` from PowerShell. If PowerShell execution policy blocks it, use `run_windows.bat` instead.

## 7. First-time Ollama setup

When the app opens, check the Setup panel.

- Click **1) Install Ollama (once)** to check for Ollama and run installation in a terminal if needed.
- Click **2) Start Ollama** if the server is not running.
- Click **Check again** after installation.
- Click **Unload all models and kill Ollama process** when you want to free model memory and stop Ollama completely.

Ollama model downloads can be large and may take time.

## 8. Choosing a model

Available choices:

- `gemma4:e2b`: fastest, lighter, suitable for smaller computers
- `gemma4:e4b`: stronger reasoning, better summaries, heavier
- `qwen3-vl:4b`: good for visual or scanned PDFs, moderate size
- `qwen3-vl:8b`: stronger visual understanding, heavier

Larger models usually produce better summaries but need more RAM and disk space.

The default model is `gemma4:e2b` because it is the fastest option for normal text-based PDFs. Use **Download selected model** to download a model. Use **Test selected model** before processing PDFs. Use **Delete selected downloaded model** to remove a downloaded model from disk when you need to save space.

The **Model context** setting controls how much text Ollama can consider in one request. `Boosted (16k)` is the default. Larger settings such as `32k` or `64k` can improve long-paper summaries, but they use more RAM and may be slower or fail on smaller computers.

## 9. Adding PDFs

Use the **2) File settings** tab.

1. Click **1) Select PDF files** to add PDFs, or drag PDFs into the list.
2. Click **2) Select folder** for the output folder.
3. Choose CSV, XLSX, or both.
4. Choose which columns to fill, such as authors, title, abstract, summary, methodology, participants, DOI, and important references.
5. Choose duplicate behavior and summary length.
6. Open the **3) Processing** tab and click **Start processing**.

If an existing CSV or Excel file already has its own headers, PaperMatrix keeps those headers first. Any selected columns that are missing are added after the existing columns. For newly processed papers, PaperMatrix fills only the columns selected in the app and leaves unselected existing columns empty.

## 10. Where the CSV/Excel file appears

The output file appears in the folder you selected.

If `research_papers_matrix.xlsx` already exists and updating existing files is enabled, PaperMatrix updates that Excel file instead of creating a new CSV-only output.

Before writing, PaperMatrix creates a timestamped backup such as:

```text
research_papers_matrix.backup_20260508_143015_123456.csv
research_papers_matrix.backup_20260508_143015_123456.xlsx
```

## 11. How duplicates are handled

PaperMatrix checks duplicates by:

- matching DOI
- matching file hash
- comparing normalized title similarity above 95 percent

You can choose to skip duplicates, ask before replacing a duplicate, or update the existing row.

## 12. Troubleshooting

**Ollama is not installed**  
Click **1) Install Ollama (once)**, then click **Check again**.

**Ollama is not running**  
Click **2) Start Ollama**.

**Model is not installed**  
Select a model and click **Download selected model**.

**The Excel file is open or locked**  
Close the spreadsheet in Excel and run processing again.

**PDF text is limited**  
The PDF may be scanned or image-heavy. Try a Qwen3-VL model and enable visual fallback only when needed. Text extraction with visual fallback is much slower because image pages require vision model calls.

**Ollama request timed out**  
Large PDFs, long summaries, high model context, or slower models can take several minutes. PaperMatrix waits up to 10 minutes for analysis requests. If a file still times out, try **Concise** or **Standard** summary length, lower **Model context**, or use a smaller model.

**A file fails**  
PaperMatrix logs the error, marks that file as failed, and continues with the remaining PDFs.

## 13. Privacy note

PaperMatrix runs locally. PDFs are processed on your computer.

The app should not upload PDFs anywhere. It calls only the local Ollama server at `http://localhost:11434`.

Optional internet access is only used when you install Ollama or download Ollama models.
