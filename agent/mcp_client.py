# Garson: siparişi MCP server'lara götürür, cevabı geri getirir.
import asyncio
import json
import os
import sys

from dotenv import load_dotenv
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

load_dotenv()  # .env dosyasındaki GITHUB_TOKEN'ı okur


async def _call_tool(command: str, args: list[str], env: dict | None,
                     tool_name: str, arguments: dict):
    # 1. Server'ı başlat (Inspector'daki "Connect" düğmesi)
    params = StdioServerParameters(command=command, args=args, env=env)

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:

            # 2. Tanış  (History'deki "initialize")
            await session.initialize()

            # 3. Aracı çağır  (History'deki "tools/call")
            result = await session.call_tool(tool_name, arguments)

            if result.isError:
                raise RuntimeError(f"MCP tool error: {result.content}")

            # 4. Cevabı Python verisine çevir
            if result.structuredContent is not None:
                return result.structuredContent.get("result", result.structuredContent)

            items = []
            for c in result.content:
                try:
                    items.append(json.loads(c.text))
                except (json.JSONDecodeError, AttributeError):
                    items.append(getattr(c, "text", str(c)))
            return items


# Kendi yazdığımız Python server'ları için (docker_server.py gibi)
def call_mcp_tool(server_script: str, tool_name: str, arguments: dict | None = None):
    return asyncio.run(
        _call_tool(sys.executable, [server_script], None, tool_name, arguments or {})
    )


# GitHub'ın hazır server'ı için (Inspector'a yazdığın ayarların aynısı)
def call_github_tool(tool_name: str, arguments: dict | None = None):
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        raise RuntimeError(".env dosyasında GITHUB_TOKEN bulunamadı.")

    return asyncio.run(_call_tool(
        "docker",
        ["run", "-i", "--rm",
         "-e", "GITHUB_PERSONAL_ACCESS_TOKEN",
         "-e", "GITHUB_TOOLSETS=issues",
         "ghcr.io/github/github-mcp-server"],
        {"GITHUB_PERSONAL_ACCESS_TOKEN": token},
        tool_name,
        arguments or {},
    ))
