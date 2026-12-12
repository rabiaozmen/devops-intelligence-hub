from mcp.server.fastmcp import FastMCP
import docker
from docker.errors import NotFound

mcp = FastMCP("Docker MCP Server")

client = docker.from_env()


@mcp.tool()
def list_containers() -> list[dict]:
    """List all Docker containers and their statuses."""

    containers = client.containers.list(all=True, ignore_removed=True)

    result = []
    for container in containers:
        try:
            result.append({
                "id": container.short_id,
                "name": container.name,
                "image": container.image.tags,
                "status": container.status,
            })
        except NotFound:
            continue  # listelendikten sonra silinen container: atla
    return result


if __name__ == "__main__":
    mcp.run()