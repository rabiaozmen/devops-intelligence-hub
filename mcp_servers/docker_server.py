
from mcp.server.fastmcp import FastMCP
import docker

mcp = FastMCP("Docker MCP Server")

client = docker.from_env()


@mcp.tool()
def list_containers() -> list[dict]:
    """List all Docker containers and their statuses."""

    containers = client.containers.list(all=True)

    return [
        {
            "id": container.short_id,
            "name": container.name,
            "image": container.image.tags,
            "status": container.status
        }
        for container in containers
    ]


if __name__ == "__main__":
    mcp.run()
