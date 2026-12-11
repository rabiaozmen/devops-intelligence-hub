# Database connection timeout

A "connection timeout" means the application could not reach the database within the allowed time.

## Common causes
- The database container is stopped or has exited (check with `docker ps -a`).
- Wrong host or port in the connection string (for example using `localhost` inside a container instead of the service name).
- The database is still starting up and not yet accepting connections.
- Too many open connections; the connection pool is exhausted.

## How to fix
1. Run `docker ps -a` and confirm the database container status is "running", not "exited".
2. If it exited, read the reason with `docker logs <db-container>` and restart it with `docker start <db-container>`.
3. Verify the host, port, user and password in the connection string.
4. Add retry logic with backoff so the app waits for the database on startup.
