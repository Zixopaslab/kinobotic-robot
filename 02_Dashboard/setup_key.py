"""Run in an interactive SSH terminal, never via chat or command-line arguments."""
import getpass
import os
from pathlib import Path
import sys
import tempfile

pipe = sys.argv[1:] == ["--pipe"] and not sys.stdin.isatty()
if not sys.stdin.isatty() and not pipe:
    raise SystemExit("Use an interactive terminal.")
folder = Path.home()/".config"/"kino-view"
folder.mkdir(mode=0o700, parents=True, exist_ok=True)
path = folder/"openai.key"
if path.exists() and (pipe or input("Replace the saved Kino API key? [y/N] ").lower() != "y"):
    raise SystemExit("Unchanged.")
key = (sys.stdin.readline() if pipe else getpass.getpass("Paste your OpenAI API key (hidden), then press Enter: ")).strip()
if not key.startswith("sk-") or not key.isascii() or not key.isprintable() or " " in key or len(key)<20:
    raise SystemExit("Key format not recognized. No changes made.")
with tempfile.NamedTemporaryFile(mode="w",dir=folder,delete=False) as out:
    os.fchmod(out.fileno(),0o600)
    out.write(key)
os.replace(out.name,path)
print("Saved privately on the Pi. Return to the Astra tab. No image has been sent.")
