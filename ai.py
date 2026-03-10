import json
import re
import boto3

# AWS credentials are read from ~/.aws/credentials or environment variables:
#   AWS_ACCESS_KEY_ID=<YOUR_KEY>
#   AWS_SECRET_ACCESS_KEY=<YOUR_SECRET>
#   AWS_DEFAULT_REGION=us-east-1
# Run `aws configure` to set them up, or export the env vars before running tidy.

MODEL_ID = 'us.anthropic.claude-3-5-haiku-20241022-v1:0'

CATEGORIES = [
    'invoices', 'receipts', 'screenshots', 'documents', 'images', 'videos',
    'code', 'archives', 'spreadsheets', 'presentations', 'music', 'ebooks', 'misc',
]


def build_toon_payload(files: list[dict]) -> str:
    n = len(files)
    header = f"files[{n}]{{name,extension,size_kb,modified}}:"
    rows = [
        f"{f['name']},{f['extension']},{f['size_kb']},{f['modified']}"
        for f in files
    ]
    return header + "\n" + "\n".join(rows)


def categorize_files(files: list[dict], region: str, model: str = MODEL_ID) -> dict:
    client = boto3.client('bedrock-runtime', region_name=region)
    toon = build_toon_payload(files)

    categories_str = ', '.join(CATEGORIES)
    prompt = f"""You are a file organizer. Given a list of files, assign each one to the most appropriate folder category.

Available categories: {categories_str}

{toon}

Respond with a JSON object mapping each filename to its category.
Example: {{"invoice_nov.pdf": "invoices", "screenshot.png": "screenshots"}}
Output only the JSON object, nothing else."""

    body = json.dumps({
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": 4096,
        "messages": [{"role": "user", "content": prompt}],
    })

    response = client.invoke_model(modelId=model, body=body)
    result = json.loads(response['body'].read())
    text = result['content'][0]['text'].strip()

    return json.loads(text)


def chat_session(
    user_message: str,
    files: list[dict],
    ignored_patterns: list[str],
    overrides: dict,
    history: list[dict],
    region: str,
    model: str = MODEL_ID,
) -> tuple[str, dict]:
    client = boto3.client('bedrock-runtime', region_name=region)

    toon = build_toon_payload(files) if files else "(no files)"
    categories_str = ', '.join(CATEGORIES)

    system = f"""You are tidy, a friendly AI file organizer assistant running in the user's terminal.
The user is organizing files in their current folder.

Current files:
{toon}

Available categories: {categories_str}
Currently ignored patterns: {ignored_patterns}
Current category overrides: {overrides}

Help the user organize their files. Keep responses short and direct.

If the user asks you to ignore, delete, or recategorize files, respond naturally AND append an actions block like this:

```actions
{{
  "ignore_patterns": ["*.dmg", "*.tmp"],
  "ignore_files": ["specific_file.txt"],
  "delete_files": ["old_installer.dmg", "junk.tmp"],
  "overrides": {{"filename.pdf": "invoices"}}
}}
```

Use "delete_files" when the user explicitly asks to delete or remove a specific file.
Only include the actions block when there are actual changes to make. Omit keys that are empty."""

    messages = history + [{"role": "user", "content": user_message}]

    body = json.dumps({
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": 1024,
        "system": system,
        "messages": messages,
    })

    response = client.invoke_model(modelId=model, body=body)
    result = json.loads(response['body'].read())
    text = result['content'][0]['text'].strip()

    actions = {}
    match = re.search(r'```actions\s*(\{.*?\})\s*```', text, re.DOTALL)
    if match:
        try:
            actions = json.loads(match.group(1))
        except Exception:
            pass
        text = text[:match.start()].strip()

    return text, actions
