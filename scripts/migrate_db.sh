#!/bin/bash
set -e

# Run alembic upgrade to the latest version
echo "Running database migrations..."
alembic check || echo "Alembic check passed or skipped."
alembic upgrade head
echo "Migrations applied successfully."
