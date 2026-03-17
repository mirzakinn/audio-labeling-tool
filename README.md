# 🎧 Audio Labeling Tool

A terminal-based tool for labeling audio recordings with **positive/negative** sentiment tags.

> **Author:** Mirzahan AKIN — Personal project

## 📌 What It Does

Plays audio files one by one and lets you categorize each as **positive** or **negative** by pressing a single key. Files are physically moved into labeled subfolders. Progress is saved automatically after every action.

## ⚙️ Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## 🚀 Usage

```bash
source venv/bin/activate
python etiketle.py
```

### Controls

| Key | Action |
|-----|--------|
| `R` | Replay current audio |
| `1` | Label as **positive** |
| `2` | Label as **negative** |
| `N` | Skip |
| `S` | Save & quit |

### Interface

```
──────────────────────────────────────────────────
  Folder : 3/72
  File   : 12/83 → audio_012.wav
──────────────────────────────────────────────────
  [R] Replay  [1] Positive  [2] Negative  [N] Skip  [S] Quit
──────────────────────────────────────────────────
```

## 🔧 Configuration

You can customize the paths at the top of `etiketle.py`:

```python
BASE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "recordings", "TR_ORIGINAL")
PROGRESS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "progress.json")
```

- **`BASE_DIR`** — Root directory containing your `.wav` files
- **`PROGRESS_FILE`** — Where progress is saved

Your folder structure should have numbered subdirectories. All `.wav` files inside each subdirectory will be scanned automatically:

```
your_audio_folder/
├── 1/
│   ├── pozitif/       ← created after labeling
│   ├── negatif/       ← created after labeling
│   └── audio.wav
├── 2/
│   └── ...
└── ...
```

## 🔒 Features

- **Resume from where you left off** — progress tracked via `progress.json`
- **Auto-save** — progress saved after every label action
- **Crash-safe** — atomic file writes + signal handlers
- **Non-blocking audio** — you can press keys while audio is still playing
- **Original filenames preserved** — only folder location changes

## 🛠️ Tech Stack

- Python 3.10+
- `sounddevice` + `soundfile`
- `readchar`

## 📎 Related Project

This tool was built for data labeling in my **TÜBİTAK 2209-B** Turkish speech emotion detection project:

🔗 [turkish-speech-emotion-edge-ai](https://github.com/mirzakinn/turkish-speech-emotion-edge-ai)
