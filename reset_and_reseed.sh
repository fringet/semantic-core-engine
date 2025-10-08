#!/bin/bash sh reset_and_reseed.sh

echo "--- TEARING DOWN THE WORLD ---"
# Stop all services and REMOVE the database volume (-v) to wipe all data
docker-compose down -v

echo "\n--- REBUILDING THE INFRASTRUCTURE ---"
# Start all services fresh in the background (-d)
docker-compose up --build -d

echo "\n--- RUNNING THE GENESIS EVENT ---"
# Run your new script to create Chapter Zero
python genesis_event.py

echo "\n--- WORLD RESET AND RESEED COMPLETE. EPOCH IS READY. ---"