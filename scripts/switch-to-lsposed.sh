#!/system/bin/sh
# Phone-side, run as root. Installs Zygisk Next + LSPosed; disables Vector if present.
# Prereq: both zips are already in /data/local/tmp, backups are done on the host.
set -eu

ZN=/data/local/tmp/Zygisk-Next-1.5.3-880-22a1bf5-release.zip
LSP=/data/local/tmp/LSPosed-v2.2.2-7954.zip

if [ ! -f "$ZN" ]; then echo "missing $ZN"; exit 1; fi
if [ ! -f "$LSP" ]; then echo "missing $LSP"; exit 1; fi
if [ -d /data/adb/modules/zygisksu ]; then echo "already installed: zygisksu"; exit 1; fi
if [ -d /data/adb/modules/zygisk_lsposed ]; then echo "already installed: zygisk_lsposed"; exit 1; fi

export BOOTMODE=true
if [ -z "${MAGISK_VER_CODE:-}" ]; then
  MAGISK_VER_CODE=$(magisk -V 2>/dev/null || true)
  if [ -n "${MAGISK_VER_CODE:-}" ]; then export MAGISK_VER_CODE; fi
fi
if [ -z "${API:-}" ]; then
  API=$(getprop ro.build.version.sdk 2>/dev/null || true)
  if [ -n "${API:-}" ]; then export API; fi
fi
if [ -z "${ARCH:-}" ]; then
  case "$(uname -m)" in
    aarch64) ARCH=arm64 ;;
    armv7l|armv8l) ARCH=arm ;;
    x86_64) ARCH=x64 ;;
    riscv64) ARCH=riscv64 ;;
  esac
  if [ -n "${ARCH:-}" ]; then export ARCH; fi
fi

echo "== install Zygisk Next =="
if ! magisk --install-module "$ZN"; then
  echo "Zygisk Next install command failed"
  rm -rf /data/adb/modules/zygisksu
  exit 1
fi
if [ ! -d /data/adb/modules/zygisksu ]; then
  echo "Zygisk Next install produced no module dir"
  exit 1
fi

echo "== install LSPosed =="
if ! magisk --install-module "$LSP"; then
  echo "LSPosed install command failed; removing fresh modules"
  rm -rf /data/adb/modules/zygisk_lsposed /data/adb/modules/zygisksu
  exit 1
fi
if [ ! -d /data/adb/modules/zygisk_lsposed ]; then
  echo "LSPosed install produced no module dir; removing fresh modules"
  rm -rf /data/adb/modules/zygisk_lsposed /data/adb/modules/zygisksu
  exit 1
fi

echo "== turn off Magisk built-in Zygisk =="
magisk --sqlite "INSERT OR REPLACE INTO settings (key, value) VALUES (\"zygisk\", 0)"
magisk --sqlite "SELECT key, value FROM settings WHERE key=\"zygisk\""

if [ -d /data/adb/modules/zygisk_vector ]; then
  echo "== disable Vector =="
  touch /data/adb/modules/zygisk_vector/disable
  if [ ! -e /data/adb/modules/zygisk_vector/disable ]; then
    echo "could not create Vector disable marker"
    exit 1
  fi
else
  echo "Vector module not found; skipping disable"
fi

echo "== move existing /data/adb/lspd aside =="
if [ -d /data/adb/lspd ]; then
  ts=$(date +%s)
  mv /data/adb/lspd "/data/adb/lspd.vector.bak.$ts"
  echo "/data/adb/lspd -> /data/adb/lspd.vector.bak.$ts"
else
  echo "no /data/adb/lspd present"
fi

echo "== done; reboot required =="
