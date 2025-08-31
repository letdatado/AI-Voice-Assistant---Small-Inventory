import os
import sys
import signal
import subprocess
from pathlib import Path

import pandas as pd
import streamlit as st

st.set_page_config(page_title="Inventory Voice Agent", page_icon="🗣️", layout="centered")
st.title("🗣️ Inventory Voice Agent")

# --- Config ---
AGENT_CMD = [sys.executable, "-u", "agent.py", "console"]  # unbuffered child
CSV_PATH = Path("data") / "general_store_inventory.csv"

# --- Session state ---
if "proc" not in st.session_state:
    st.session_state.proc = None
if "pid" not in st.session_state:
    st.session_state.pid = None


# --- Helpers ---
def _is_running() -> bool:
    p = st.session_state.proc
    return p is not None and p.poll() is None


def start_agent():
    if _is_running():
        return
    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"

    popen_kwargs = dict(
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,   # no transcript capture
        stderr=subprocess.DEVNULL,   # no transcript capture
        env=env,
    )
    if os.name == "nt":
        popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP

    p = subprocess.Popen(AGENT_CMD, **popen_kwargs)
    st.session_state.proc = p
    st.session_state.pid = p.pid


def stop_agent():
    p = st.session_state.proc
    if not p:
        return
    try:
        if os.name == "nt":
            try:
                p.send_signal(signal.CTRL_BREAK_EVENT)  # type: ignore[attr-defined]
                p.wait(timeout=2)
            except Exception:
                pass
        else:
            try:
                p.send_signal(signal.SIGINT)
                p.wait(timeout=2)
            except Exception:
                pass

        if p.poll() is None:
            try:
                p.terminate()
                p.wait(timeout=3)
            except Exception:
                pass

        if p.poll() is None:
            p.kill()
    finally:
        st.session_state.proc = None


# --- Controls ---
c1, c2 = st.columns(2)
with c1:
    st.button(
        "▶️ Start session",
        type="primary",
        width="stretch",
        on_click=start_agent,
        disabled=_is_running(),
    )
with c2:
    st.button(
        "⏹️ End session",
        width="stretch",
        on_click=stop_agent,
        disabled=not _is_running(),
    )

status = "running ✅" if _is_running() else "stopped ⏸️"
st.caption(f"Status: **{status}**  |  PID: {st.session_state.pid or '—'}")

st.markdown("---")

# --- CSV table only ---
st.subheader("📦 Inventory (CSV)")

@st.cache_data(show_spinner=False)
def load_csv(path: Path):
    try:
        if not path.exists():
            return None
        return pd.read_csv(path)
    except Exception:
        return None

df = load_csv(CSV_PATH)
if df is None:
    st.warning(f"Could not find or open `{CSV_PATH.as_posix()}`.")
else:
    st.dataframe(df, width="stretch", height=460)
