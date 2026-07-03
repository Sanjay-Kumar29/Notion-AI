import os
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import json
import logging
import asyncio
from typing import Dict, Any, List, Optional
import pandas as pd
from dotenv import load_dotenv

# Load env variables
load_dotenv()

# Setup logging to stderr because stdout is reserved for JSON-RPC messages
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    stream=sys.stderr
)
logger = logging.getLogger("mcp_server")

try:
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    import mcp.types as types
    from mcp.server.models import InitializationOptions
except ImportError as e:
    logger.error(f"Failed to import mcp SDK: {e}")
    sys.exit(1)

from notion_helper import NotionHelper

# Instantiate Notion Helper
NOTION_TOKEN = os.getenv("NOTION_TOKEN")
if not NOTION_TOKEN:
    logger.error("NOTION_TOKEN environment variable not set.")
    # We will instantiate it anyway, but tools will fail if token is missing
    notion = None
else:
    notion = NotionHelper(NOTION_TOKEN)

# Initialize MCP Server
server = Server("notion-analyst-mcp")

@server.list_tools()
async def handle_list_tools() -> List[types.Tool]:
    """List available tools."""
    return [
        types.Tool(
            name="read_database",
            description="Reads all pages/rows from a Notion database as a flattened JSON array. Good for full inspections.",
            inputSchema={
                "type": "object",
                "properties": {
                    "database_id": {"type": "string", "description": "The Notion Database ID"}
                },
                "required": ["database_id"]
            }
        ),
        types.Tool(
            name="get_schema",
            description="Gets the column names (properties) and their Notion data types (e.g. number, select, date) for a database.",
            inputSchema={
                "type": "object",
                "properties": {
                    "database_id": {"type": "string", "description": "The Notion Database ID"}
                },
                "required": ["database_id"]
            }
        ),
        types.Tool(
            name="filter_rows",
            description="Filters database rows in python using pandas-like logic. Supports eq, ne, gt, lt, gte, lte, contains, is_empty, is_not_empty.",
            inputSchema={
                "type": "object",
                "properties": {
                    "database_id": {"type": "string", "description": "The Notion Database ID"},
                    "filter_criteria": {
                        "type": "array",
                        "description": "List of filters to apply, e.g. [{'column': 'Status', 'operator': 'equals', 'value': 'Rejected'}]",
                        "items": {
                            "type": "object",
                            "properties": {
                                "column": {"type": "string", "description": "Column name to filter"},
                                "operator": {
                                    "type": "string", 
                                    "enum": ["equals", "not_equals", "greater_than", "less_than", "greater_than_or_equal", "less_than_or_equal", "contains", "is_empty", "is_not_empty"],
                                    "description": "Filter operator"
                                },
                                "value": {"type": "any", "description": "Value to compare against"}
                            },
                            "required": ["column", "operator"]
                        }
                    }
                },
                "required": ["database_id", "filter_criteria"]
            }
        ),
        types.Tool(
            name="aggregate",
            description="Calculates aggregates (sum, average, count, min, max) on a numeric column, optionally grouped by another column.",
            inputSchema={
                "type": "object",
                "properties": {
                    "database_id": {"type": "string", "description": "The Notion Database ID"},
                    "column": {"type": "string", "description": "Column to aggregate"},
                    "operation": {
                        "type": "string", 
                        "enum": ["sum", "average", "count", "min", "max"],
                        "description": "Aggregation operation"
                    },
                    "group_by": {"type": "string", "description": "Optional column name to group by (e.g. Month)"}
                },
                "required": ["database_id", "column", "operation"]
            }
        ),
        types.Tool(
            name="write_row",
            description="[DESTRUCTIVE] Creates a new row/page in a Notion database. Requires confirmation before running.",
            inputSchema={
                "type": "object",
                "properties": {
                    "database_id": {"type": "string", "description": "The Notion Database ID"},
                    "row_data": {
                        "type": "object",
                        "description": "Key-value pair of column names and values to write, e.g. {'Product': 'Phone', 'Revenue': 800}"
                    }
                },
                "required": ["database_id", "row_data"]
            }
        ),
        types.Tool(
            name="update_row",
            description="[DESTRUCTIVE] Updates properties on an existing row (page) by ID. Requires confirmation before running.",
            inputSchema={
                "type": "object",
                "properties": {
                    "page_id": {"type": "string", "description": "The Notion Page ID to update"},
                    "updates": {
                        "type": "object",
                        "description": "Key-value pair of column names and their new values"
                    },
                    "database_id": {
                        "type": "string", 
                        "description": "Optional Database ID. Recommended to speed up property schema lookup."
                    }
                },
                "required": ["page_id", "updates"]
            }
        ),
        types.Tool(
            name="delete_row",
            description="[DESTRUCTIVE] Archives (deletes) a row (page) from Notion by ID. Requires confirmation before running.",
            inputSchema={
                "type": "object",
                "properties": {
                    "page_id": {"type": "string", "description": "The Notion Page ID to archive"}
                },
                "required": ["page_id"]
            }
        ),
        types.Tool(
            name="generate_chart",
            description="Prepares statistical data for the frontend to render as an interactive Rechart. Returns structured JSON.",
            inputSchema={
                "type": "object",
                "properties": {
                    "data": {
                        "type": "array",
                        "description": "List of data objects, e.g., [{'Month': 'Jan', 'Revenue': 200}]",
                        "items": {"type": "object"}
                    },
                    "chart_type": {
                        "type": "string",
                        "enum": ["bar", "line", "pie", "area"],
                        "description": "Type of chart"
                    },
                    "x_key": {"type": "string", "description": "Key for the X axis or labels (e.g. Month)"},
                    "y_keys": {
                        "type": "array", 
                        "items": {"type": "string"},
                        "description": "List of keys for values/metrics (e.g. ['Revenue', 'Units Sold'])"
                    },
                    "title": {"type": "string", "description": "Title of the chart"}
                },
                "required": ["data", "chart_type", "x_key", "y_keys"]
            }
        )
    ]

@server.call_tool()
async def handle_call_tool(name: str, arguments: Dict[str, Any]) -> List[types.TextContent]:
    """Execute tools."""
    global notion
    if not notion:
        # Re-check env in case it was loaded later
        token = os.getenv("NOTION_TOKEN")
        if not token:
            return [types.TextContent(type="text", text=json.dumps({"error": "NOTION_TOKEN is not set in backend/.env"}))]
        notion = NotionHelper(token)

    try:
        if name == "read_database":
            db_id = arguments["database_id"]
            rows = await notion.query_database(db_id)
            return [types.TextContent(type="text", text=json.dumps(rows))]

        elif name == "get_schema":
            db_id = arguments["database_id"]
            schema = await notion.get_schema(db_id)
            return [types.TextContent(type="text", text=json.dumps(schema))]

        elif name == "filter_rows":
            db_id = arguments["database_id"]
            criteria = arguments["filter_criteria"]
            rows = await notion.query_database(db_id)
            
            if not rows:
                return [types.TextContent(type="text", text=json.dumps([]))]
                
            df = pd.DataFrame(rows)
            
            # Filter rows sequentially using pandas
            for crit in criteria:
                col = crit["column"]
                op = crit["operator"]
                val = crit.get("value")
                
                if col not in df.columns:
                    continue
                    
                if op == "equals":
                    df = df[df[col] == val]
                elif op == "not_equals":
                    df = df[df[col] != val]
                elif op == "greater_than":
                    df = df[df[col] > float(val)]
                elif op == "less_than":
                    df = df[df[col] < float(val)]
                elif op == "greater_than_or_equal":
                    df = df[df[col] >= float(val)]
                elif op == "less_than_or_equal":
                    df = df[df[col] <= float(val)]
                elif op == "contains":
                    # Handle lists (multi-select) or strings
                    def contains_val(row_val):
                        if isinstance(row_val, list):
                            return val in row_val
                        return str(val).lower() in str(row_val).lower()
                    df = df[df[col].apply(contains_val)]
                elif op == "is_empty":
                    df = df[df[col].isna() | (df[col] == "") | (df[col].apply(lambda x: isinstance(x, list) and len(x) == 0))]
                elif op == "is_not_empty":
                    df = df[~(df[col].isna() | (df[col] == "") | (df[col].apply(lambda x: isinstance(x, list) and len(x) == 0)))]
            
            filtered_rows = df.to_dict(orient="records")
            return [types.TextContent(type="text", text=json.dumps(filtered_rows))]

        elif name == "aggregate":
            db_id = arguments["database_id"]
            col = arguments["column"]
            op = arguments["operation"]
            group_by = arguments.get("group_by")
            
            rows = await notion.query_database(db_id)
            if not rows:
                return [types.TextContent(type="text", text=json.dumps({"error": "No data found to aggregate"}))]
                
            df = pd.DataFrame(rows)
            if col not in df.columns:
                return [types.TextContent(type="text", text=json.dumps({"error": f"Column '{col}' does not exist in database."}))]
                
            # Cast column to numeric
            df[col] = pd.to_numeric(df[col], errors="coerce")
            
            # Map operations
            agg_func = op
            if op == "average":
                agg_func = "mean"
                
            if group_by:
                if group_by not in df.columns:
                    return [types.TextContent(type="text", text=json.dumps({"error": f"Grouping column '{group_by}' does not exist."}))]
                # If grouping column contains lists (multi-select), convert to string/tuple
                df[group_by] = df[group_by].apply(lambda x: ", ".join(x) if isinstance(x, list) else x)
                result_df = df.groupby(group_by)[col].agg(agg_func).reset_index()
                # Rename aggregated column back
                result_df.columns = [group_by, f"{op}_of_{col}"]
                result = result_df.to_dict(orient="records")
            else:
                val = df[col].agg(agg_func)
                # handle NaN
                if pd.isna(val):
                    val = 0
                result = {f"{op}_of_{col}": val}
                
            return [types.TextContent(type="text", text=json.dumps(result))]

        elif name == "write_row":
            db_id = arguments["database_id"]
            row_data = arguments["row_data"]
            new_row = await notion.create_page(db_id, row_data)
            return [types.TextContent(type="text", text=json.dumps(new_row))]

        elif name == "update_row":
            page_id = arguments["page_id"]
            updates = arguments["updates"]
            db_id = arguments.get("database_id")
            
            # If database_id is not provided, fetch page parent info
            if not db_id:
                url = f"{notion.base_url}/pages/{page_id}"
                response = await notion.client.get(url)
                response.raise_for_status()
                page_data = response.json()
                parent = page_data.get("parent", {})
                if parent.get("type") == "database_id":
                    db_id = parent["database_id"]
                else:
                    return [types.TextContent(type="text", text=json.dumps({"error": "Could not identify parent database for updating properties."}))]
            
            updated_row = await notion.update_page(page_id, updates, db_id)
            return [types.TextContent(type="text", text=json.dumps(updated_row))]

        elif name == "delete_row":
            page_id = arguments["page_id"]
            deleted_row = await notion.archive_page(page_id)
            return [types.TextContent(type="text", text=json.dumps(deleted_row))]

        elif name == "generate_chart":
            # This tool doesn't modify Notion; it formats aggregate metrics for Recharts
            chart_config = {
                "type": "chart",
                "chart_type": arguments["chart_type"],
                "x_key": arguments["x_key"],
                "y_keys": arguments["y_keys"],
                "title": arguments.get("title", f"{arguments['chart_type'].title()} Chart"),
                "data": arguments["data"]
            }
            return [types.TextContent(type="text", text=json.dumps(chart_config))]
            
        else:
            return [types.TextContent(type="text", text=json.dumps({"error": f"Tool '{name}' not found."}))]
            
    except Exception as e:
        logger.error(f"Error executing tool {name}: {e}", exc_info=True)
        return [types.TextContent(type="text", text=json.dumps({"error": str(e)}))]

async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="notion-analyst-mcp",
                server_version="0.1.0",
                capabilities=server.get_capabilities()
            )
        )

if __name__ == "__main__":
    asyncio.run(main())
