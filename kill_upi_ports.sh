#!/bin/bash
# Kill any process using the UPI project's ports (5001 = user, 7001 = bank).
# Run this if you get "Address already in use" after closing terminals.
# Usage: ./kill_upi_ports.sh   or   bash kill_upi_ports.sh

for port in 5001 7001; do
  pids=$(lsof -ti :$port 2>/dev/null)
  if [ -n "$pids" ]; then
    echo "Killing process(es) on port $port: $pids"
    echo "$pids" | xargs kill -9 2>/dev/null
  else
    echo "Port $port is free."
  fi
done
echo "Done. You can start upi_machine.py again."
