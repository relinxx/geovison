import json
import sys
from pathlib import Path

try:
    import chromadb
except Exception as e:
    print("ERROR: chromadb is not installed in this environment.")
    print("Hint: activate venv and run from backend project root: 'python agent/zoning_agent/inspect_chroma.py'")
    sys.exit(1)


def peek_collection(col, n: int = 5):
    """Return a lightweight preview of a collection's docs and metadatas."""
    try:
        # Newer API
        recs = col.peek(n)
        return {
            "ids": recs.get("ids", [])[:n],
            "metadatas": recs.get("metadatas", [])[:n],
            "documents": [
                (recs.get("documents", [])[:n] or [])[:n]
            ][0],
        }
    except Exception:
        # Fallback to get first N
        try:
            got = col.get(limit=n)
            return {
                "ids": got.get("ids", [])[:n],
                "metadatas": got.get("metadatas", [])[:n],
                "documents": got.get("documents", [])[:n],
            }
        except Exception as e:
            return {"error": f"peek failed: {e}"}


def main():
    # Default Chroma path (from your note)
    default_path = Path(__file__).resolve().parent / "src" / "chroma_db"
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else default_path

    if not path.exists():
        print(json.dumps({"error": f"Chroma path not found: {path}"}, indent=2))
        sys.exit(1)

    client = chromadb.PersistentClient(path=str(path))

    cols = client.list_collections()
    out = {"path": str(path), "collections": []}

    for c in cols:
        try:
            name = getattr(c, "name", None) or c.name
            count = c.count()
            preview = peek_collection(c, n=5)
            out["collections"].append({
                "name": name,
                "count": int(count),
                "preview": preview,
            })
        except Exception as e:
            out["collections"].append({
                "name": getattr(c, "name", "<unknown>"),
                "error": str(e),
            })

    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
