# 🗣️ Inventory Voice Assistant

An AI-powered **voice-enabled inventory assistant** built with [LiveKit Agents](https://docs.livekit.io/agents/), [Streamlit](https://streamlit.io/), and modern NLP tools.  
The assistant can **search, filter, and update store inventory** using natural language — with both **voice and text interaction**.

---

## ✨ Features

- 🎤 **Voice interaction** via LiveKit + Google Realtime API.
- 📦 **Inventory management**:
  - Lookup item location (shelf + bin).
  - Check available quantities.
  - Filter by type, brand, or price.
  - Semantic search by description (powered by `sentence-transformers` + `faiss`).
  - (Optional) Update stock quantities with confirmation.
- 📊 **Streamlit web app** for running and monitoring sessions.
- 🧾 **CSV-based backend** for easy data management.
- 🔊 **Noise cancellation** support for clearer conversations.

---

## 🗂️ Project Structure

.

├── agent.py # Defines the LiveKit agent and session

├── app.py # Streamlit app to launch and control sessions

├── tools.py # Inventory query/update tools (semantic search, fuzzy matching, etc.)

├── prompts.py # System and session instructions for the AI

├── requirements.txt # Python dependencies

├── .env # Environment variables (not shared in repo)

└── data/general_store_inventory.csv # Example inventory CSV

## ⚙️Setup:
### 1. Clone & Create Virtual Environment
git clone https://github.com/your-username/inventory-voice-assistant.git
`cd inventory-voice-assistant`
`python -m venv .venv`
`source .venv/bin/activate` 

### 2. Install Dependencies
pip install --upgrade pip
pip install -r requirements.txt

### 3. Environmental Variables
- Path to your CSV inventory file
    - INVENTORY_CSV_PATH=data/general_store_inventory.csv

- Embedding model for semantic search
    - EMBED_MODEL=all-MiniLM-L6-v2

- Top-K results for semantic search
    - TOP_K=5

- (LiveKit / Google API keys as required)
    - LIVEKIT_API_KEY=...
    - LIVEKIT_API_SECRET=...

## 🚀Usage

### Run the application in CLI
- `python agent.py console`

### Run the application with Streamlit UI:
- `streamlit run app.py`
- Click ▶️ Start session to launch the voice agent, and ⏹️ End session to stop it.



📦 Inventory CSV Format

The assistant expects the CSV file to contain the following columns:
- Item name
- Item type
- Brand
- Item Description
- Price (USD)
- Quantity Available
- Shelf
- Bin
If any columns are missing, the app will raise an error.


🛠️ Tools (Functions Available to the Agent)

- `get_item_location(name)` → Shelf & bin lookup.
- `get_item_quantity(name)` → Stock count lookup.
- `get_item_price(name)` → Price lookup.
- `get_item_details(name)` → All details for an item.
- `search_by_description(query, k)` → Semantic search.
- `search_by_filters(type, brand, max_price)` → Filter-based search.
- `update_quantity(name, delta)` → Adjust stock (with confirmation).

🗣️ Prompts

The assistant persona ("Kate") is configured in prompts.py.

- Agent Instruction: Defines behavior (concise, spoken-friendly, tool-first).

- Session Instruction: Defines how to introduce itself and guide interactions.

🧑‍💻 Contributing

- Pull requests and feature suggestions are welcome!

Possible future improvements:
- Add support for multiple languages.
- Enhance noise cancellation with more models.
- Integrate with a live database instead of CSV.
- Improve the Front End, with transcription and other features.