# tidy

> AI-powered file organizer CLI for Mac. Drop into any folder, chat with the AI, and let it sort your files.

![tidy terminal](assets/screenshot.png)

---

## Features

- **Interactive terminal** — type `tidyai` in any folder to enter the tidy session
- **AI categorization** — Claude reads filenames and metadata, suggests smart folders
- **Chat interface** — ask tidy to ignore files, change categories, or delete things in plain language
- **Dry run** — always preview before anything moves
- **Undo** — reverse the last run instantly
- **Run history** — SQLite log of every session
- **Mac notifications** — native alert when a run completes
- **Safe fallback** — if AI fails, falls back to extension-based sorting

---

## Requirements

- macOS
- Python 3.11+
- AWS account with Bedrock access
- Claude 3.5 Haiku enabled in AWS Bedrock console

---

## Install

```bash
pipx install git+https://github.com/simonfallman/tidy
```

> Don't have pipx? `pip install pipx && pipx ensurepath`

### AWS credentials

```bash
brew install awscli
aws configure
# Enter: Access Key ID, Secret Key, Region (us-east-1), output (json)
```

### Enable the model in AWS Bedrock

1. AWS Console → Bedrock → Model access
2. Enable **Claude 3.5 Haiku**
3. Wait ~1 minute

---

## Usage

```bash
cd ~/Downloads
tidyai
```

### Commands

```
/dry-run    preview what would be organized
/run        organize files for real
/undo       reverse the last /run
/scan       rescan the folder
/stats      view run history
/exit       quit
```

Or just chat:

```
tidy> ignore all .dmg files
tidy> put the goodwill spreadsheets in a folder called research
tidy> delete old_installer.pkg
```

---

## Privacy

**tidy never opens or reads your files.** Not a single byte of file content is ever accessed.

The only data sent to Claude via AWS Bedrock is:
- Filename
- File extension
- File size
- Last modified date

That's it. No file contents, no previews, no thumbnails. Claude categorizes purely based on the filename and extension — which is enough. `invoice_nov_2026.pdf` doesn't need to be opened to know it's an invoice.

AWS Bedrock does not use API request data for model training. Session history lives only in memory and is gone when you `/exit`. Run history is stored locally at `~/.tidy/history.db` and never leaves your machine.

---

## Cost

Using Claude 3.5 Haiku on Bedrock — roughly **$0.01 per session**. Basically free.

---

## TOON — Token-Oriented Object Notation

Every time tidy asks Claude to categorize files, it has to describe those files in text. The naive approach is JSON — but JSON is verbose. Every key is repeated for every row, every value is quoted, every object is wrapped in braces. For 50 files that adds up fast.

TOON is a compact tabular format designed specifically for sending structured data to LLMs. Fields are declared once in a header, rows are plain comma-separated values:

```
files[50]{name,extension,size_kb,modified}:
invoice_nov.pdf,.pdf,142.3,2026-03-01
screenshot.png,.png,89.1,2026-03-09
project_backup.zip,.zip,4821.0,2026-02-28
...
```

Compare to the equivalent JSON:
```json
[
  {"name": "invoice_nov.pdf", "extension": ".pdf", "size_kb": 142.3, "modified": "2026-03-01"},
  {"name": "screenshot.png", "extension": ".png", "size_kb": 89.1, "modified": "2026-03-09"},
  {"name": "project_backup.zip", "extension": ".zip", "size_kb": 4821.0, "modified": "2026-02-28"}
]
```

TOON is ~40-60% fewer tokens for the same data. Claude reads it just as accurately — the tabular structure is unambiguous and LLMs handle it well. At scale, this matters: tidy runs daily, processes files in batches of 50, and every token saved is money not spent.

---

## Supported categories

`invoices` · `receipts` · `screenshots` · `documents` · `images` · `videos` · `code` · `archives` · `spreadsheets` · `presentations` · `music` · `ebooks` · `misc`

Customizable in `ai.py`.

---

## Troubleshooting

**"Invocation of model ID not supported"**
- Make sure the model is enabled in AWS Console → Bedrock → Model access

**"Could not connect to Bedrock"**
- Run `aws configure` and verify your region matches where the model is enabled

**Files not moving**
- Use `/dry-run` first to preview
- Check folder permissions: `ls -la ~/Downloads`

