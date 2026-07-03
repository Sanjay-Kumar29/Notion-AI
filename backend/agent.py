import os
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Tuple, Optional
import httpx
from dotenv import load_dotenv

# Load env
load_dotenv()

# Logger setup
logger = logging.getLogger("agent")
audit_logger = logging.getLogger("audit")
audit_logger.setLevel(logging.INFO)

# Setup audit log file
audit_file = os.path.join(os.path.dirname(__file__), "audit.log")
fh = logging.FileHandler(audit_file)
fh.setFormatter(logging.Formatter('[%(asctime)s] [%(levelname)s] %(message)s', datefmt='%Y-%m-%d %H:%M:%S'))
audit_logger.addHandler(fh)

# MCP Imports
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Define MCP server params
server_params = StdioServerParameters(
    command=sys.executable,
    args=[os.path.join(os.path.dirname(__file__), "mcp_server.py")],
    env=os.environ.copy()
)

DESTRUCTIVE_TOOLS = {"write_row", "update_row", "delete_row"}

class AgentEngine:
    def __init__(self):
        self.provider, self.client, self.model = self._setup_llm_client()

    def _setup_llm_client(self) -> Tuple[str, Any, str]:
        """Dynamically set up client based on available environment variables."""
        gemini_key = os.getenv("GEMINI_API_KEY")
        openai_key = os.getenv("OPENAI_API_KEY")
        anthropic_key = os.getenv("ANTHROPIC_API_KEY")

        if gemini_key:
            logger.info("Using Google Gemini API via OpenAI compatibility layer.")
            from openai import OpenAI
            client = OpenAI(
                api_key=gemini_key,
                base_url="https://generativelanguage.googleapis.com/v1beta/openai/"
            )
            # Use gemini-1.5-flash for speed and reliability, or gemini-2.5-flash if available
            return "gemini", client, "gemini-1.5-flash"
            
        elif openai_key:
            logger.info("Using native OpenAI API.")
            from openai import OpenAI
            client = OpenAI(api_key=openai_key)
            return "openai", client, "gpt-4o-mini"
            
        elif anthropic_key:
            logger.info("Using Anthropic Claude API.")
            from anthropic import Anthropic
            client = Anthropic(api_key=anthropic_key)
            return "anthropic", client, "claude-3-5-sonnet-20241022"
            
        else:
            logger.warning("No LLM API keys found. Please set GEMINI_API_KEY, OPENAI_API_KEY, or ANTHROPIC_API_KEY.")
            return "none", None, "none"

    def log_audit(self, tool_name: str, parameters: Dict[str, Any], status: str, result_summary: str):
        """Log an entry to the audit log."""
        log_msg = f"[Tool: {tool_name}] | Params: {json.dumps(parameters)} | Status: {status} | Result: {result_summary}"
        audit_logger.info(log_msg)

    def _convert_mcp_tools_for_llm(self, mcp_tools: List[Any]) -> List[Dict[str, Any]]:
        """Format MCP tools to target LLM Schema."""
        tools_list = []
        for t in mcp_tools:
            if self.provider in ["openai", "gemini"]:
                tools_list.append({
                    "type": "function",
                    "function": {
                        "name": t.name,
                        "description": t.description,
                        "parameters": t.inputSchema
                    }
                })
            elif self.provider == "anthropic":
                tools_list.append({
                    "name": t.name,
                    "description": t.description,
                    "input_schema": t.inputSchema
                })
        return tools_list

    async def run_chat(self, user_message: str, history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Main chat orchestrator handling conversation and tool execution loop."""
        if self.provider == "none":
            return {
                "text": "Error: No LLM provider set. Add `GEMINI_API_KEY` to backend/.env",
                "pending_confirmation": False
            }

        # Initialize current session messages
        # format: [{"role": "user"/"assistant", "content": "..."}] or tool calls
        formatted_messages = []
        for h in history:
            formatted_messages.append({"role": h["role"], "content": h["content"]})
            
        # Append latest user message
        formatted_messages.append({"role": "user", "content": f"Current system date/time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}. User query: {user_message}"})

        # Connect to MCP server to fetch tool schemas
        async with stdio_client(server_params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                
                # Fetch available tools
                mcp_tools_res = await session.list_tools()
                llm_tools = self._convert_mcp_tools_for_llm(mcp_tools_res.tools)
                
                # Run execution loop
                max_iterations = 6
                for i in range(max_iterations):
                    # Invoke LLM
                    logger.info(f"Invoking LLM {self.model} (Iteration {i+1})")
                    
                    tool_calls = []
                    text_content = ""
                    
                    if self.provider in ["openai", "gemini"]:
                        response = self.client.chat.completions.create(
                            model=self.model,
                            messages=formatted_messages,
                            tools=llm_tools,
                            tool_choice="auto"
                        )
                        msg = response.choices[0].message
                        text_content = msg.content or ""
                        # Add assistant message to tracking
                        formatted_messages.append(msg)
                        
                        if msg.tool_calls:
                            tool_calls = msg.tool_calls
                            
                    elif self.provider == "anthropic":
                        # Anthropic specific client call
                        # Convert format to Anthropic messages
                        anthropic_msgs = []
                        system_prompt = "You are a helpful Notion AI Analyst agent. Today is " + datetime.now().strftime("%Y-%m-%d") + "."
                        
                        for m in formatted_messages:
                            # Skip system role (handled separately in Anthropic)
                            if m["role"] == "system":
                                system_prompt = m["content"]
                                continue
                            # map roles
                            role = m["role"]
                            if role == "tool":
                                # Tool results are blocks in Anthropic
                                # For simplicity, convert tool role to user role block in system
                                role = "user"
                            anthropic_msgs.append({"role": role, "content": m["content"]})

                        response = self.client.messages.create(
                            model=self.model,
                            max_tokens=4096,
                            system=system_prompt,
                            messages=anthropic_msgs,
                            tools=llm_tools
                        )
                        text_content = "".join([c.text for c in response.content if c.type == "text"])
                        formatted_messages.append({"role": "assistant", "content": text_content})
                        
                        # extract tool calls
                        for c in response.content:
                            if c.type == "tool_use":
                                tool_calls.append(c)

                    # If no tool calls, we are finished
                    if not tool_calls:
                        # Scan final text content for chart JSON to render
                        chart_data = self._extract_chart_from_text(text_content)
                        return {
                            "text": text_content,
                            "chart": chart_data,
                            "pending_confirmation": False
                        }
                    
                    # Intercept destructive tool calls
                    for tc in tool_calls:
                        t_name = tc.function.name if hasattr(tc, "function") else tc.name
                        t_args = json.loads(tc.function.arguments) if hasattr(tc, "function") else tc.input
                        t_id = tc.id
                        
                        if t_name in DESTRUCTIVE_TOOLS:
                            logger.info(f"Intercepted destructive tool: {t_name}")
                            # Record confirmation parameters
                            # Save state including: history, tool call info, and arguments
                            # Filter out complex objects from formatted_messages for JSON compliance
                            serializable_history = []
                            for m in formatted_messages[:-1]: # exclude the latest assistant tool-call response message
                                if hasattr(m, "model_dump"):
                                    serializable_history.append(m.model_dump())
                                elif isinstance(m, dict):
                                    serializable_history.append(m)
                                else:
                                    serializable_history.append(dict(m))
                                    
                            return {
                                "text": f"I need your confirmation before performing this action: {t_name}",
                                "pending_confirmation": True,
                                "confirmation_data": {
                                    "tool_name": t_name,
                                    "arguments": t_args,
                                    "tool_call_id": t_id,
                                    "history": serializable_history
                                }
                            }
                            
                    # Execute read-only tools immediately
                    # Currently we only process the first tool call for simplicity or run them in sequence
                    for tc in tool_calls:
                        t_name = tc.function.name if hasattr(tc, "function") else tc.name
                        t_args = json.loads(tc.function.arguments) if hasattr(tc, "function") else tc.input
                        t_id = tc.id
                        
                        logger.info(f"Executing read-only tool: {t_name} with args {t_args}")
                        tool_result_str = ""
                        try:
                            res = await session.call_tool(t_name, t_args)
                            tool_result_str = "".join([c.text for c in res.content if c.type == "text"])
                            self.log_audit(t_name, t_args, "SUCCESS", tool_result_str[:200])
                        except Exception as e:
                            logger.error(f"Tool execution failed: {e}")
                            tool_result_str = json.dumps({"error": str(e)})
                            self.log_audit(t_name, t_args, "FAILED", str(e))
                            
                        # Append tool response back to conversation
                        if self.provider in ["openai", "gemini"]:
                            formatted_messages.append({
                                "role": "tool",
                                "tool_call_id": t_id,
                                "name": t_name,
                                "content": tool_result_str
                            })
                        elif self.provider == "hard": # Fallback
                            pass
                        elif self.provider == "anthropic":
                            # For Anthropic, append tool result block
                            formatted_messages.append({
                                "role": "user",
                                "content": f"Tool result for tool '{t_name}': {tool_result_str}"
                            })
                            
                    # Loop will continue to next iteration, calling LLM with tool result

        return {
            "text": "Agent execution exceeded max loop iterations.",
            "pending_confirmation": False
        }

    async def execute_confirmed_action(self, confirmation_data: Dict[str, Any]) -> Dict[str, Any]:
        """Executes a previously intercepted destructive action and completes the chat."""
        t_name = confirmation_data["tool_name"]
        t_args = confirmation_data["arguments"]
        t_id = confirmation_data["tool_call_id"]
        history = confirmation_data["history"]

        logger.info(f"Executing confirmed destructive tool: {t_name} with arguments {t_args}")
        
        # 1. Execute the destructive tool
        tool_result_str = ""
        async with stdio_client(server_params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                try:
                    res = await session.call_tool(t_name, t_args)
                    tool_result_str = "".join([c.text for c in res.content if c.type == "text"])
                    self.log_audit(t_name, t_args, "SUCCESS (CONFIRMED)", tool_result_str[:200])
                except Exception as e:
                    logger.error(f"Destructive tool execution failed: {e}")
                    tool_result_str = json.dumps({"error": str(e)})
                    self.log_audit(t_name, t_args, "FAILED (CONFIRMED)", str(e))
                    
                # Fetch fresh tool schemas to run the LLM response
                mcp_tools_res = await session.list_tools()
                llm_tools = self._convert_mcp_tools_for_llm(mcp_tools_res.tools)

                # 2. Append tool response to history
                # We need to construct the LLM assistant tool-call response message that was omitted previously
                assistant_message = None
                if self.provider in ["openai", "gemini"]:
                    assistant_message = {
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [{
                            "id": t_id,
                            "type": "function",
                            "function": {
                                "name": t_name,
                                "arguments": json.dumps(t_args)
                            }
                        }]
                    }
                    history.append(assistant_message)
                    history.append({
                        "role": "tool",
                        "tool_call_id": t_id,
                        "name": t_name,
                        "content": tool_result_str
                    })
                elif self.provider == "anthropic":
                    # Anthropic style tool results
                    history.append({"role": "assistant", "content": f"Calling tool {t_name}..."})
                    history.append({
                        "role": "user",
                        "content": f"Tool result for tool '{t_name}': {tool_result_str}"
                    })

                # 3. Call the LLM to get the final answer explaining the execution results
                logger.info(f"Invoking LLM {self.model} for final explanation.")
                
                text_content = ""
                if self.provider in ["openai", "gemini"]:
                    response = self.client.chat.completions.create(
                        model=self.model,
                        messages=history,
                        tools=llm_tools
                    )
                    text_content = response.choices[0].message.content or ""
                elif self.provider == "anthropic":
                    # Reconstruct prompt for Anthropic
                    anthropic_msgs = []
                    system_prompt = "You are a helpful Notion AI Analyst agent."
                    for m in history:
                        if m["role"] == "system":
                            system_prompt = m["content"]
                            continue
                        anthropic_msgs.append({"role": m["role"], "content": m["content"]})
                        
                    response = self.client.messages.create(
                        model=self.model,
                        max_tokens=4096,
                        system=system_prompt,
                        messages=anthropic_msgs,
                        tools=llm_tools
                    )
                    text_content = "".join([c.text for c in response.content if c.type == "text"])

                chart_data = self._extract_chart_from_text(text_content)
                return {
                    "text": text_content,
                    "chart": chart_data,
                    "pending_confirmation": False
                }

    def _extract_chart_from_text(self, text: str) -> Optional[Dict[str, Any]]:
        """Parses LLM text response to check if it has embedded a chart schema."""
        # Check if the LLM outputted a JSON chart block
        # Look for text like {"type": "chart", ...} or clean json
        try:
            if "type" in text and "chart_type" in text and "data" in text:
                # Simple extraction: look for json code block first
                if "```json" in text:
                    parts = text.split("```json")
                    for p in parts[1:]:
                        code_block = p.split("```")[0].strip()
                        parsed = json.loads(code_block)
                        if isinstance(parsed, dict) and parsed.get("type") == "chart":
                            return parsed
                # Fallback: look for raw json object in the text
                start_idx = text.find('{"type": "chart"')
                if start_idx == -1:
                    start_idx = text.find('{"type":"chart"')
                if start_idx != -1:
                    # Parse balanced curly braces
                    brace_count = 0
                    for idx in range(start_idx, len(text)):
                        if text[idx] == '{':
                            brace_count += 1
                        elif text[idx] == '}':
                            brace_count -= 1
                            if brace_count == 0:
                                parsed = json.loads(text[start_idx:idx+1])
                                if isinstance(parsed, dict) and parsed.get("type") == "chart":
                                    return parsed
        except Exception as e:
            logger.warning(f"Failed to parse chart block from text: {e}")
        return None
