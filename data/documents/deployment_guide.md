# Deployment guide

This guide describes how services are deployed and how to keep documentation current.

## Deployment steps
1. Build the image: `docker build -t <service>:<version> .`
2. Run database migrations before starting the new version.
3. Start the container and wait until its health check reports "healthy".
4. Verify the main endpoint returns HTTP 200.

## Keeping documentation updated
- Update this guide whenever a deployment step, port or environment variable changes.
- Record the date and the reason for each change at the bottom of the document.
- Link related GitHub issues so others can follow the history.
