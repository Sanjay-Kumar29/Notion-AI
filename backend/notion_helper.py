import httpx
import logging
from typing import Dict, Any, List, Optional

logger = logging.getLogger("notion_helper")

class NotionHelper:
    def __init__(self, token: str):
        self.token = token
        self.base_url = "https://api.notion.com/v1"
        self.headers = {
            "Authorization": f"Bearer {token}",
            "Notion-Version": "2022-06-28",
            "Content-Type": "application/json"
        }
        self.client = httpx.AsyncClient(headers=self.headers, timeout=30.0)

    async def close(self):
        await self.client.aclose()

    async def search_databases(self) -> List[Dict[str, Any]]:
        """Search for all databases shared with this integration."""
        url = f"{self.base_url}/search"
        payload = {
            "filter": {
                "value": "database",
                "property": "object"
            }
        }
        response = await self.client.post(url, json=payload)
        response.raise_for_status()
        data = response.json()
        results = []
        for db in data.get("results", []):
            title_list = db.get("title", [])
            title = "".join([t.get("plain_text", "") for t in title_list]) if title_list else "Untitled"
            results.append({
                "id": db["id"],
                "title": title,
                "properties": db.get("properties", {})
            })
        return results

    async def get_database(self, database_id: str) -> Dict[str, Any]:
        """Fetch database details including schema."""
        url = f"{self.base_url}/databases/{database_id}"
        response = await self.client.get(url)
        response.raise_for_status()
        return response.json()

    async def get_schema(self, database_id: str) -> Dict[str, str]:
        """Return simplified schema map: column_name -> column_type."""
        db_details = await self.get_database(database_id)
        properties = db_details.get("properties", {})
        schema = {}
        for name, prop in properties.items():
            schema[name] = prop["type"]
        return schema

    async def query_database(self, database_id: str, filter_criteria: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Query database rows and return as flattened JSON objects with page_id."""
        url = f"{self.base_url}/databases/{database_id}/query"
        payload = {}
        # Simple Notion-side filter if passed directly, or filter rows in Python
        if filter_criteria:
            payload["filter"] = filter_criteria
            
        rows = []
        has_more = True
        start_cursor = None
        
        while has_more:
            if start_cursor:
                payload["start_cursor"] = start_cursor
            response = await self.client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            
            for page in data.get("results", []):
                rows.append(self._flatten_page(page))
                
            has_more = data.get("has_more", False)
            start_cursor = data.get("next_cursor", None)
            
        return rows

    async def create_page(self, database_id: str, properties: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new page (row) in a database."""
        url = f"{self.base_url}/pages"
        # Get schema to serialize types correctly
        schema = await self.get_schema(database_id)
        notion_properties = self._build_notion_properties(properties, schema)
        
        payload = {
            "parent": {"database_id": database_id},
            "properties": notion_properties
        }
        response = await self.client.post(url, json=payload)
        response.raise_for_status()
        return self._flatten_page(response.json())

    async def update_page(self, page_id: str, properties: Dict[str, Any], database_id: str) -> Dict[str, Any]:
        """Update properties on an existing page (row)."""
        url = f"{self.base_url}/pages/{page_id}"
        # Get schema to serialize types correctly
        schema = await self.get_schema(database_id)
        notion_properties = self._build_notion_properties(properties, schema)
        
        payload = {
            "properties": notion_properties
        }
        response = await self.client.patch(url, json=payload)
        response.raise_for_status()
        return self._flatten_page(response.json())

    async def archive_page(self, page_id: str) -> Dict[str, Any]:
        """Archive (delete) a page."""
        url = f"{self.base_url}/pages/{page_id}"
        payload = {
            "archived": True
        }
        response = await self.client.patch(url, json=payload)
        response.raise_for_status()
        return self._flatten_page(response.json())

    def _flatten_page(self, page: Dict[str, Any]) -> Dict[str, Any]:
        """Convert a complex Notion page object into a flat key-value dictionary."""
        flat = {
            "_page_id": page["id"],
            "_url": page.get("url", "")
        }
        properties = page.get("properties", {})
        for name, prop in properties.items():
            prop_type = prop.get("type")
            val = None
            if prop_type == "title":
                val = "".join([t.get("plain_text", "") for t in prop.get("title", [])])
            elif prop_type == "rich_text":
                val = "".join([t.get("plain_text", "") for t in prop.get("rich_text", [])])
            elif prop_type == "number":
                val = prop.get("number")
            elif prop_type == "select":
                select_obj = prop.get("select")
                val = select_obj.get("name") if select_obj else None
            elif prop_type == "multi_select":
                val = [item.get("name") for item in prop.get("multi_select", [])]
            elif prop_type == "date":
                date_obj = prop.get("date")
                val = date_obj.get("start") if date_obj else None
            elif prop_type == "checkbox":
                val = prop.get("checkbox")
            elif prop_type == "formula":
                formula_obj = prop.get("formula", {})
                f_type = formula_obj.get("type")
                val = formula_obj.get(f_type) if f_type else None
            elif prop_type == "status":
                status_obj = prop.get("status")
                val = status_obj.get("name") if status_obj else None
            else:
                # Unsupported or complex type, representation fallback
                val = str(prop.get(prop_type)) if prop_type else None
            
            flat[name] = val
        return flat

    def _build_notion_properties(self, flat_props: Dict[str, Any], schema: Dict[str, str]) -> Dict[str, Any]:
        """Convert flat dictionary values into structured Notion properties based on the schema."""
        notion_props = {}
        for name, val in flat_props.items():
            if name.startswith("_"):
                continue  # Skip private fields like _page_id
            
            if name not in schema:
                # Log warning or skip
                continue
                
            prop_type = schema[name]
            
            if val is None:
                notion_props[name] = {prop_type: None}
                continue
                
            if prop_type == "title":
                notion_props[name] = {"title": [{"text": {"content": str(val)}}]}
            elif prop_type == "rich_text":
                notion_props[name] = {"rich_text": [{"text": {"content": str(val)}}]}
            elif prop_type == "number":
                try:
                    notion_props[name] = {"number": float(val) if "." in str(val) else int(val)}
                except ValueError:
                    notion_props[name] = {"number": val}
            elif prop_type == "select":
                notion_props[name] = {"select": {"name": str(val)}}
            elif prop_type == "multi_select":
                names = val if isinstance(val, list) else [str(val)]
                notion_props[name] = {"multi_select": [{"name": n} for n in names]}
            elif prop_type == "date":
                notion_props[name] = {"date": {"start": str(val)}}
            elif prop_type == "checkbox":
                notion_props[name] = {"checkbox": bool(val)}
            elif prop_type == "status":
                notion_props[name] = {"status": {"name": str(val)}}
                
        return notion_props
