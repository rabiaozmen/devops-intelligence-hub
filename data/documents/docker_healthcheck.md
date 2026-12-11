# Docker container health check failures

A container is marked "unhealthy" when its HEALTHCHECK command fails several times in a row.

## Common causes
- The application starts slower than the health check `start_period`, so early checks fail.
- The health check calls an endpoint (for example `/health`) that does not exist or returns a non-200 status.
- The container depends on a database that is not running, so the app cannot become healthy.

## How to fix
1. Inspect the health log: `docker inspect --format='{{json .State.Health}}' <container>`.
2. Increase `start_period` and `interval` if the app needs more time to boot.
3. Make sure every dependency (database, cache) is running before the app starts.
4. Check container logs with `docker logs <container>`.
