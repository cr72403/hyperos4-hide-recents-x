#!/system/bin/sh
# Phone-side, run as root. Software rollback: remove ZN + LSPosed, re-enable Vector,
# restore the pre-switch /data/adb/lspd backup, and turn Magisk built-in Zygisk back on.
set -eu

if [ ! -d /data/adb/modules/zygisk_vector ]; then
  echo "Vector module missing; cannot restore"
  exit 1
fi

BACKUP=$(ls -d /data/adb/lspd.vector.bak.* 2>/dev/null | sort | tail -n 1 || true)
if [ -z "$BACKUP" ]; then
  echo "no /data/adb/lspd.vector.bak.* backup found; aborting"
  exit 1
fi

rm -f /data/adb/modules/zygisk_vector/disable
rm -rf /data/adb/modules/zygisk_lsposed
rm -rf /data/adb/modules/zygisksu

echo "restoring $BACKUP -> /data/adb/lspd"
rm -rf /data/adb/lspd
mv "$BACKUP" /data/adb/lspd

magisk --sqlite "INSERT OR REPLACE INTO settings (key, value) VALUES (\"zygisk\", 1)"
magisk --sqlite "SELECT key, value FROM settings WHERE key=\"zygisk\""
echo "restored; reboot required"
