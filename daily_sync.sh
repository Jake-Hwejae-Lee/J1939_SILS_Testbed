#!/bin/bash
# ==============================================================================
# Daily Automated Git Sync & Push Execution Wrapper
# ==============================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_FILE="$SCRIPT_DIR/sync_log.txt"

echo "========================================================" >> "$LOG_FILE"
echo "[$(date '+%Y-%m-%d %H:%M:%S')] Starting automated daily sync..." >> "$LOG_FILE"

# Execute python sync script
/usr/bin/python3 "$SCRIPT_DIR/sync_and_push.py" >> "$LOG_FILE" 2>&1

EXIT_CODE=$?
if [ $EXIT_CODE -eq 0 ]; then
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Sync completed successfully." >> "$LOG_FILE"
else
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] Sync failed with exit code $EXIT_CODE." >> "$LOG_FILE"
fi
echo "========================================================" >> "$LOG_FILE"
