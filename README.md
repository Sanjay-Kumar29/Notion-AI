# Notion AI Analyst 🚀

Notion AI Analyst is a premium full-stack application featuring a natural language interface that lets you query, aggregate, visual-chart, and write/manipulate your Notion databases.

It combines a **FastAPI backend** running a local **Model Context Protocol (MCP) server** exposing 8 Notion data tools, an **LLM Agent orchestrator** (supporting Gemini, OpenAI, and Claude) with an intercepted confirmation flow for writes, and a **Vite + React frontend** with a stunning dark glassmorphism theme and interactive **Recharts** visualizations.

---

## Features

1. **Natural Language Queries**: Ask plain English questions like `"What is the total revenue for Laptops?"` or `"Which tasks are marked Done?"`
2. **Interactive Charting**: Asks the agent to aggregate trends and show charts (e.g. `"Show sales by month as a chart"`), rendered on-the-fly using responsive Recharts (Bar, Line, Area, or Pie).
3. **Multi-step Agentic Decisions**: Chained actions (e.g. *"delete all leads marked rejected"* loops over a query then calls deletes).
4. **Destructive Action Safety Confirmation**: Before running any write, update, or archive operation, the agent intercepts the tool call, prompts the frontend with a warning panel, and executes only after explicit user confirmation.
5. **Session & Audit Logs**: The frontend streams console logs of backend actions, and the backend writes a structured trace of all executions in a persistent `backend/audit.log` file.

---

## Project Structure

```text
/ai-analyst (root)
  ├── setup_notion_samples.py # Programmatic database setup script
  ├── README.md               # Setup and usage guide
  /backend
    ├── .env.example          # Sample environment variables
    ├── requirements.txt      # Python dependencies
    ├── main.py              # FastAPI endpoints (/chat, /confirm, /databases)
    ├── mcp_server.py        # Notion tools MCP server
    ├── notion_helper.py     # Notion REST client & flatter
    ├── agent.py             # Agent loop and tool caller
    └── audit.log            # Structured operation audit trail
  /frontend
    ├── package.json          # Node dependencies
    ├── index.html            # Vite entrypoint
    ├── tailwind.config.js    # Tailwind v3 setup
    └── /src
        ├── main.jsx
        ├── App.jsx          # Main UI layout
        ├── index.css        # Glassmorphic and Tailwind styles
        └── /components
            ├── ChatWindow.jsx       # Chat feed, MD tables, Recharts
            ├── DatabaseSelector.jsx # Sidebar database selector
            └── ConfirmationPrompt.jsx # Amber safety confirm buttons
```

---

## Installation & Setup

### 1. Notion API Integration setup
1. Go to the [Notion Integrations Portal](https://www.notion.so/my-integrations) and click **+ New integration**.
2. Give it a name (e.g., "AI Analyst"), select the workspace, and set capability permissions (Read content, Update content, Insert content).
3. Copy the **Internal Integration Token** (e.g., starts with `secret_...`).
4. In your Notion workspace, create a new Page (e.g., called "AI Analyst Workspace").
5. Share this page with your integration: Click the `...` menu on the top right of the page -> **Add connections** -> Select your integration ("AI Analyst").

### 2. Configure Environment Variables
Create a file named `.env` inside the `backend/` directory:
```bash
cp backend/.env.example backend/.env
```
Open `backend/.env` and paste your tokens:
```env
NOTION_TOKEN=secret_your_notion_integration_token
GEMINI_API_KEY=your_gemini_api_key_from_google_ai_studio
```

### 3. Bootstrap Sample Databases
To test the application instantly without configuring databases manually, run the programmatic setup script. This script searches for your shared Notion page and creates two pre-populated sample databases under it: **Sales** and **Tasks**.

1. Create a python virtual environment and activate it:
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```
2. Install Python dependencies:
   ```bash
   pip install -r backend/requirements.txt
   ```
3. Run the setup script:
   ```bash
   python setup_notion_samples.py
   ```
   *Note: This will output the IDs of the newly created "Sales" and "Tasks" databases.*

---

## Running the Application

### Start the FastAPI Backend
From the root workspace directory, run:
```bash
# Windows / macOS
python -m uvicorn backend.main:app --reload --port 8000
```
The server will start on `http://localhost:8000`.

### Start the React Frontend
In a new terminal, run:
```bash
cd frontend
npm run dev
```
The frontend will start on `http://localhost:5173`. Open this URL in your browser to begin querying!

---

## Audit Logs & Safety Flow

- **Audit Logs**: All tool executions are written to [backend/audit.log](file:///c:/Users/Sanjay%20Kumar%20N/Desktop/Ai%20analyst/backend/audit.log).
- **Safety**: Try typing: `"Delete all tasks marked Rejected"` or `"Add a sale: Product Laptop, Revenue 2000, Month January, Units Sold 2"`. Notice that the agent halts and renders a confirmation prompt before running!
