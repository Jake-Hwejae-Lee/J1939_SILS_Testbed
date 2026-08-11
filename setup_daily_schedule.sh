#!/bin/bash
# ==============================================================================
# Setup Automated Daily Schedule for macOS (via Crontab)
# Default Time: Every day at 23:00 (11:00 PM KST)
# ==============================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_SCRIPT="$SCRIPT_DIR/daily_sync.sh"
HOUR=${1:-23}
MINUTE=${2:-00}

# Grant execution rights
chmod +x "$TARGET_SCRIPT"
chmod +x "$SCRIPT_DIR/sync_and_push.py"

# Remove any existing sync cron job
crontab -l 2>/dev/null | grep -v "J1939_SILS_Testbed/daily_sync.sh" > /tmp/current_cron || true

# Add new cron schedule
echo "$MINUTE $HOUR * * * \"$TARGET_SCRIPT\" >/dev/null 2>&1" >> /tmp/current_cron
crontab /tmp/current_cron
rm /tmp/current_cron

echo "================================================================="
echo "[SUCCESS] Daily GitHub Sync registered to crontab!"
echo "Scheduled Time : Every day at $(printf "%02d" $HOUR):$(printf "%02d" $MINUTE)"
echo "Target Script  : $TARGET_SCRIPT"
echo "Log File       : $SCRIPT_DIR/sync_log.txt"
echo "================================================================="
echo "To check active crontab, run: crontab -l"
