import os
import sys
import httpx
import asyncio
from dotenv import load_dotenv

# Load env from backend/.env or root
load_dotenv(dotenv_path="backend/.env")
load_dotenv()

NOTION_TOKEN = os.getenv("NOTION_TOKEN")

async def create_sample_databases():
    if not NOTION_TOKEN:
        print("ERROR: NOTION_TOKEN is not defined in .env or environment variables.")
        sys.exit(1)
        
    headers = {
        "Authorization": f"Bearer {NOTION_TOKEN}",
        "Notion-Version": "2022-06-28",
        "Content-Type": "application/json"
    }
    
    async with httpx.AsyncClient(headers=headers, timeout=30.0) as client:
        # Step 1: Find a page to create databases under (using search)
        print("Searching for shared parent page...")
        search_payload = {
            "filter": {
                "value": "page",
                "property": "object"
            }
        }
        res = await client.post("https://api.notion.com/v1/search", json=search_payload)
        if res.status_code != 200:
            print(f"Error searching for parent page: {res.text}")
            return
            
        results = res.json().get("results", [])
        if not results:
            print("ERROR: No shared pages found. Please share at least one Notion Page with your integration first!")
            return
            
        # Select first page found
        parent_page = results[0]
        parent_id = parent_page["id"]
        parent_title = "Untitled Page"
        if parent_page.get("properties") and "title" in parent_page["properties"]:
            title_list = parent_page["properties"]["title"].get("title", [])
            if title_list:
                parent_title = title_list[0].get("plain_text", "Untitled Page")
        print(f"Found parent page: '{parent_title}' (ID: {parent_id})")
        
        # Step 2: Create "Sales" Database
        print("\nCreating 'Sales' database...")
        sales_payload = {
            "parent": {"type": "page_id", "page_id": parent_id},
            "title": [{"type": "text", "text": {"content": "Sales"}}],
            "properties": {
                "Product": {"title": {}},
                "Revenue": {"number": {"format": "dollar"}},
                "Month": {"select": {
                    "options": [
                        {"name": "January", "color": "blue"},
                        {"name": "February", "color": "orange"},
                        {"name": "March", "color": "green"},
                        {"name": "April", "color": "purple"},
                        {"name": "May", "color": "red"}
                    ]
                }},
                "Units Sold": {"number": {"format": "number"}}
            }
        }
        
        res = await client.post("https://api.notion.com/v1/databases", json=sales_payload)
        if res.status_code == 200:
            sales_db_id = res.json()["id"]
            print(f"SUCCESS: Created 'Sales' database with ID: {sales_db_id}")
            # Insert sample rows
            sales_data = [
                {"Product": "Laptop", "Revenue": 4500, "Month": "January", "Units Sold": 3},
                {"Product": "Smartphone", "Revenue": 3200, "Month": "January", "Units Sold": 4},
                {"Product": "Laptop", "Revenue": 6000, "Month": "February", "Units Sold": 4},
                {"Product": "Tablet", "Revenue": 1500, "Month": "February", "Units Sold": 3},
                {"Product": "Smartphone", "Revenue": 4000, "Month": "March", "Units Sold": 5},
                {"Product": "Monitor", "Revenue": 800, "Month": "March", "Units Sold": 2},
                {"Product": "Laptop", "Revenue": 3000, "Month": "April", "Units Sold": 2},
                {"Product": "Tablet", "Revenue": 2000, "Month": "April", "Units Sold": 4}
            ]
            for row in sales_data:
                row_payload = {
                    "parent": {"database_id": sales_db_id},
                    "properties": {
                        "Product": {"title": [{"text": {"content": row["Product"]}}]},
                        "Revenue": {"number": row["Revenue"]},
                        "Month": {"select": {"name": row["Month"]}},
                        "Units Sold": {"number": row["Units Sold"]}
                    }
                }
                await client.post("https://api.notion.com/v1/pages", json=row_payload)
            print("Populated 'Sales' database with 8 sample records.")
        else:
            print(f"Failed to create 'Sales' database: {res.text}")

        # Step 3: Create "Tasks" Database
        print("\nCreating 'Tasks' database...")
        tasks_payload = {
            "parent": {"type": "page_id", "page_id": parent_id},
            "title": [{"type": "text", "text": {"content": "Tasks"}}],
            "properties": {
                "Task": {"title": {}},
                "Status": {"select": {
                    "options": [
                        {"name": "To Do", "color": "red"},
                        {"name": "In Progress", "color": "yellow"},
                        {"name": "Done", "color": "green"},
                        {"name": "Rejected", "color": "gray"}
                    ]
                }},
                "Due Date": {"date": {}}
            }
        }
        
        res = await client.post("https://api.notion.com/v1/databases", json=tasks_payload)
        if res.status_code == 200:
            tasks_db_id = res.json()["id"]
            print(f"SUCCESS: Created 'Tasks' database with ID: {tasks_db_id}")
            # Insert sample rows
            tasks_data = [
                {"Task": "Review Sales Revenue", "Status": "Done", "Due Date": "2026-06-25"},
                {"Task": "Design Notion Agent Arch", "Status": "Done", "Due Date": "2026-06-28"},
                {"Task": "Implement MCP Server tools", "Status": "In Progress", "Due Date": "2026-07-02"},
                {"Task": "Build interactive Recharts", "Status": "To Do", "Due Date": "2026-07-05"},
                {"Task": "Write comprehensive tests", "Status": "To Do", "Due Date": "2026-07-08"},
                {"Task": "Archive old documents", "Status": "Rejected", "Due Date": "2026-06-30"}
            ]
            for row in tasks_data:
                row_payload = {
                    "parent": {"database_id": tasks_db_id},
                    "properties": {
                        "Task": {"title": [{"text": {"content": row["Task"]}}]},
                        "Status": {"select": {"name": row["Status"]}},
                        "Due Date": {"date": {"start": row["Due Date"]}}
                    }
                }
                await client.post("https://api.notion.com/v1/pages", json=row_payload)
            print("Populated 'Tasks' database with 6 sample records.")
        else:
            print(f"Failed to create 'Tasks' database: {res.text}")

if __name__ == "__main__":
    asyncio.run(create_sample_databases())
