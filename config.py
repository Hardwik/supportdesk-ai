"""Central settings for SupportDesk AI. Change things here, not inside the code."""
import os
from pathlib import Path


def load_api_key():
    """Windows: a key saved with `setx` only reaches NEW terminals. Read it from the
    user's saved environment so already-open terminals work too."""
    if os.environ.get("ANTHROPIC_API_KEY") or os.name != "nt":
        return
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
            os.environ["ANTHROPIC_API_KEY"] = winreg.QueryValueEx(k, "ANTHROPIC_API_KEY")[0]
    except OSError:
        pass  # no key saved; the SDK will raise a clear error

ROOT = Path(__file__).parent

# --- Knowledge source -------------------------------------------------------
PRODUCT_NAME = "Plausible Analytics"
DOCS_DIR = ROOT / "data" / "plausible-docs" / "docs"   # folder of .md files
DOCS_BASE_URL = "https://plausible.io/docs/"            # where each page lives online
INDEX_PATH = ROOT / "data" / "index.npz"                # built by ingest.py

# --- Retrieval ---------------------------------------------------------------
EMBED_MODEL = "BAAI/bge-small-en-v1.5"   # free, runs locally on CPU
EMBED_CACHE = str(ROOT / "data" / "models")   # where the embedding model is downloaded
CHUNK_CHARS = 1500                        # target size of one text chunk
TOP_K = 6                                 # how many chunks we send to Claude

# --- Answering ---------------------------------------------------------------
CLAUDE_MODEL = "claude-opus-5-5"
EFFORT = "low"            # low | medium | high: support chat needs speed more than deep thought
MAX_TOKENS = 16000
