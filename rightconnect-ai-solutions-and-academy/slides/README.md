# Slide Decks (PowerPoint Generator)

Generates two PowerPoint decks with speaker notes:

| File | Deck |
|---|---|
| `output/01-free-webinar-idea-to-app.pptx` | Free webinar, 16 January 2027 (17 slides) |
| `output/02-paid-program-idea-to-app.pptx` | Paid program, all 4 sessions (32 slides) |

## 1. Edit your details

Open [config.py](config.py) and update your name, program dates, price, and links.
Slide text is in [content_free_webinar.py](content_free_webinar.py) and [content_paid_program.py](content_paid_program.py).

## 2. Build the decks

Requires Python 3.9 or newer.

**Mac / Linux**

```bash
cd rightconnect-ai-solutions-and-academy/slides
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python build_decks.py
```

**Windows (PowerShell)**

```powershell
cd rightconnect-ai-solutions-and-academy\slides
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python build_decks.py
```

Build only one deck with `python build_decks.py --only free` or `--only paid`.

Next time, just activate the virtual environment and run `python build_decks.py`.
Rebuilding overwrites the files in `output/`, so make manual design changes in PowerPoint only after your text is final—or save the edited copy under a different name.

## Slide types

Each slide in the content files is a `dict` with a `type`:

| Type | Use for |
|---|---|
| `title` | Opening or closing slide |
| `section` | Session divider or live-demo slide |
| `bullets` | Bullet points (start an item with `-- ` for a sub-point) |
| `cards` | 2–6 boxes with a heading and short text |
| `table` | Headers and rows |
| `code` | Prompts or terminal commands |
| `compare` | Two columns, such as poor vs clear prompt |
| `steps` | Arrow flow, such as a roadmap |

Wrap text in `**double asterisks**` to make it bold. Add `notes="..."` for speaker notes.
