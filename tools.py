# Import Libraries
import os
import logging  # print useful messages to the console
import threading  # a lock so two calls don’t edit the CSV at the same time
import numpy as np
import pandas as pd
from dotenv import load_dotenv
from typing import List, Dict, Any, Optional
from livekit.agents import function_tool
import faiss  # fast vector search
from sentence_transformers import SentenceTransformer  # text embeddings
from rapidfuzz import fuzz  # fuzzy string matching

# Load env vars
load_dotenv()

# Configurations
CSV_PATH = os.getenv("INVENTORY_CSV_PATH", "general_store_inventory.csv")
EMBED_MODEL = os.getenv("EMBED_MODEL", "all-MiniLM-L6-v2")
TOP_K_DEFAULT = int(os.getenv("TOP_K", "5"))

_df_lock = threading.Lock()  # A lock for safe updates.
_df: Optional[pd.DataFrame] = None  # The in-memory CSV as pandas dataframe.
_index: Optional[faiss.Index] = None  # FAISS vector index
_emb_model: Optional[SentenceTransformer] = None  # The embedding model instance
_rowid_to_idx: Optional[np.ndarray] = None  # The CSV row index mapping
_last_mtime: float = 0.0  # makes updates atomic (no race conditions).

REQUIRED_COLUMNS = [
    "Item name",
    "Item type",
    "Brand",
    "Item Description",
    "Price (USD)",
    "Quantity Available",
    "Shelf",
    "Bin",
]

def _load_csv() -> pd.DataFrame:
    """
    Helper function to sanitize the CSV.
    """
    if not os.path.exists(CSV_PATH):
        raise FileNotFoundError(
            f"CSV not found at {CSV_PATH}. Set INVENTORY_CSV_PATH in .env file."
        )
    df = pd.read_csv(CSV_PATH)
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"CSV is missing required columns: {missing}")

    # Set data types
    df["Item name"] = df["Item name"].astype(str)
    df["Item type"] = df["Item type"].astype(str)
    df["Brand"] = df["Brand"].astype(str)
    df["Item Description"] = df["Item Description"].astype(str)
    df["Price (USD)"] = pd.to_numeric(df["Price (USD)"], errors="coerce").fillna(0.0)
    df["Quantity Available"] = (
        pd.to_numeric(df["Quantity Available"], errors="coerce").fillna(0).astype(int)
    )
    df["Shelf"] = df["Shelf"].astype(str)
    df["Bin"] = df["Bin"].astype(str)
    df.reset_index(drop=True, inplace=True)
    return df

def _ensure_indexes():
    # Globals to be modified:
    global _df, _index, _emb_model, _rowid_to_idx, _last_mtime

    # Wrap everything in threading.Lock()
    with _df_lock:
        mtime = os.path.getmtime(CSV_PATH) if os.path.exists(CSV_PATH) else 0.0
        if _df is not None and mtime == _last_mtime and _index is not None:
            return

        logging.info("Loading CSV and building/refreshing the index")
        _df = _load_csv()
        _emb_model = _emb_model or SentenceTransformer(EMBED_MODEL)

        texts = (
            _df["Item name"].fillna("")
            + " "
            + _df["Brand"].fillna("")
            + " "
            + _df["Item Description"].fillna("")
        ).to_list()

        emb = _emb_model.encode(texts, normalize_embeddings=True)
        emb = np.array(emb, dtype="float32")

        dim = emb.shape[1]
        _index = faiss.IndexFlatIP(dim)
        _index.add(emb)

        _rowid_to_idx = np.arange(len(_df), dtype=np.int64)
        _last_mtime = mtime
        logging.info("Indexes ready: %d items", len(_df))

def _to_item_dict(r: pd.Series) -> Dict[str, Any]:
    return {
        "name": r["Item name"],
        "type": r["Item type"],
        "brand": r["Brand"],
        "description": r["Item Description"],
        "price_usd": float(r["Price (USD)"]),
        "qty": int(r["Quantity Available"]),
        "shelf": r["Shelf"],
        "bin": r["Bin"],
    }

def _exact_row_by_name(name: str) -> Optional[pd.Series]:
    assert _df is not None
    m = _df[_df["Item name"].str.casefold() == name.casefold()]
    if not m.empty:
        return m.iloc[0]
    # fuzzy fallback
    m2 = _df["Item name"].apply(lambda x: fuzz.token_sort_ratio(x.lower(), name.lower()))
    best_idx = int(m2.idxmax()) if len(m2) else None
    if best_idx is not None and m2.iloc[best_idx] >= 85:  # threshold
        return _df.iloc[best_idx]
    return None

def _semantic_search(query: str, k: int = TOP_K_DEFAULT) -> List[Dict[str, Any]]:
    assert _df is not None and _index is not None and _emb_model is not None
    qv = _emb_model.encode([query], normalize_embeddings=True).astype("float32")
    D, I = _index.search(qv, min(k, len(_df)))
    out = []
    for score, idx in zip(D[0].tolist(), I[0].tolist()):
        r = _df.iloc[idx]
        d = _to_item_dict(r)
        d["score"] = float(score)
        out.append(d)
    return out




# ----------------------------
#           TOOLS
# ----------------------------


@function_tool()
async def get_item_location(name: str) -> dict:  # type: ignore
    """
    Return shelf & bin for an item by name. Fuzzy matches allowed (>=85).
    """
    _ensure_indexes()
    row = _exact_row_by_name(name)
    if row is not None:
        return {
            "name": row["Item name"],
            "brand": row["Brand"],
            "shelf": row["Shelf"],
            "bin": row["Bin"],
        }
    return {"error": f"Item '{name}' not found."}

@function_tool()
async def get_item_quantity(name: str) -> dict:  # type: ignore
    """
    Return quantity available for an item by name. Fuzzy matches allowed.
    """
    _ensure_indexes()
    row = _exact_row_by_name(name)
    if row is not None:
        return {"name": row["Item name"], "qty": int(row["Quantity Available"])}
    return {"error": f"Item '{name}' not found."}

@function_tool()
async def search_by_description(query: str, k: Optional[int] = None) -> dict:  # type: ignore
    """
    Semantic search over name+brand+description. Returns top-k matches with scores.
    """
    _ensure_indexes()
    k = k or TOP_K_DEFAULT
    results = _semantic_search(query, k=k)
    return {"query": query, "results": results}

@function_tool()
async def search_by_filters(
    type: Optional[str] = None,
    brand: Optional[str] = None,
    max_price: Optional[float] = None,
) -> dict:  # type: ignore
    """
    Filter by type/brand/price. Returns up to 20 matches.
    """
    _ensure_indexes()
    df = _df.copy()
    if type:
        df = df[df["Item type"].str.contains(type, case=False, na=False)]
    if brand:
        df = df[df["Brand"].str.contains(brand, case=False, na=False)]
    if max_price is not None:
        df = df[df["Price (USD)"] <= float(max_price)]
    rows = [_to_item_dict(r) for _, r in df.head(20).iterrows()]
    return {"count": len(rows), "results": rows}

@function_tool()
async def update_quantity(name: str, delta: int) -> dict:  # type: ignore
    """
    (Optional) Adjust stock. Writes through to CSV (atomic rewrite). Ask user to confirm before calling.
    """
    _ensure_indexes()
    global _df, _last_mtime
    with _df_lock:
        row = _exact_row_by_name(name)
        if row is None:
            return {"error": f"Item '{name}' not found."}
        idx = int(row.name)
        old_qty = int(_df.at[idx, "Quantity Available"])
        new_qty = max(0, old_qty + int(delta))
        _df.at[idx, "Quantity Available"] = new_qty

        # atomic write: to temp then replace
        tmp = CSV_PATH + ".tmp"
        _df.to_csv(tmp, index=False)
        os.replace(tmp, CSV_PATH)
        _last_mtime = os.path.getmtime(CSV_PATH)

        return {"name": _df.at[idx, "Item name"], "old_qty": old_qty, "new_qty": new_qty}

@function_tool()
async def get_item_price(name: str) -> dict:  # type: ignore
    """
    Return price (USD) for an item by name. Fuzzy matches allowed.
    """
    _ensure_indexes()
    row = _exact_row_by_name(name)
    if row is None:
        return {"error": f"Item '{name}' not found."}
    return {"name": row["Item name"], "price_usd": float(row["Price (USD)"])}

@function_tool()
async def get_item_details(name: str) -> dict:  # type: ignore
    """
    Return name, brand, type, price, qty, shelf, bin for an item.
    """
    _ensure_indexes()
    row = _exact_row_by_name(name)
    if row is None:
        return {"error": f"Item '{name}' not found."}
    return _to_item_dict(row)
