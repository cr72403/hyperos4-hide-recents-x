#!/usr/bin/env python3
"""Narrow HyperChanger's LSPosed scope to com.miui.home only.

HyperChanger declares 58 packages in META-INF/xposed/scope.list and sets
staticScope=true, so LSPosed Manager does not let you remove packages from its
scope. For devices that also hide root/environment from banking or payment apps,
injecting HyperChanger into Alipay/WeChat/banks/GMS is an unnecessary exposure.

LSPosed keeps a narrowed scope in its database across reboots. Edit it while
the LSPosed daemon is NOT running:

  1. adb shell "su -c 'touch /data/adb/modules/zygisk_lsposed/disable'"
  2. adb reboot   # wait until the phone has booted
  3. python3 scripts/narrow-hyperchanger-scope.py
  4. adb shell "su -c 'rm -f /data/adb/modules/zygisk_lsposed/disable'"
  5. adb reboot

Requires: adb, Python 3, and a working root shell (su) on the device.
"""

import argparse
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time

MODULE_PKG = "btm.m.os4.systemuihook"
KEEP_PKG = "com.miui.home"
DB_PATH = "/data/adb/lspd/config/modules_config.db"
LSPOSED_DIR = "/data/adb/modules/zygisk_lsposed"
DISABLE_MARKER = LSPOSED_DIR + "/disable"

_db_suffixes = ("", "-wal", "-shm")


def adb_prefix(serial):
    return ["adb"] + (["-s", serial] if serial else [])


def adb_shell(serial, command, check=True):
    """Run a root shell command on the device and return stdout text."""
    proc = subprocess.run(
        adb_prefix(serial) + ["shell", "su -c " + shlex_quote(command)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(
            "adb shell failed ({}): {}\n{}".format(
                proc.returncode, command, proc.stderr.strip()
            )
        )
    return proc.stdout


def shlex_quote(s):
    return "'" + s.replace("'", "'\\''") + "'"


def adb_exec_out(serial, command, check=True):
    """Run a root command and capture raw bytes (for sqlite files)."""
    proc = subprocess.run(
        adb_prefix(serial) + ["exec-out", "su -c " + shlex_quote(command)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(
            "adb exec-out failed ({}): {}".format(
                proc.returncode, proc.stderr.decode("utf-8", "replace").strip()
            )
        )
    return proc.stdout


def pull_db(serial, dest_dir):
    """Pull modules_config.db (and its WAL/SHM if present). Return pulled suffixes."""
    pulled = []
    for suffix in _db_suffixes:
        remote = DB_PATH + suffix
        data = adb_exec_out(serial, "cat " + remote, check=False)
        if not data:
            continue
        with open(os.path.join(dest_dir, "modules_config.db" + suffix), "wb") as f:
            f.write(data)
        pulled.append(suffix)
    if "" not in pulled:
        raise RuntimeError("could not read " + DB_PATH)
    return pulled


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-s", "--serial", help="adb device serial (optional)")
    parser.add_argument(
        "--backup-dir",
        help="where to save the original database files (default: a fresh temp dir)",
    )
    args = parser.parse_args()
    serial = args.serial

    # Make sure we are not editing a database that a running lspd still has open.
    if not adb_shell(serial, "test -f " + DISABLE_MARKER + " && echo yes", check=False).strip():
        sys.exit(
            "LSPosed is not disabled for this boot.\n"
            "Run these two commands first, then run this script again:\n"
            "  adb shell \"su -c 'touch " + DISABLE_MARKER + "'\"\n"
            "  adb reboot"
        )
    if adb_shell(serial, "pidof lspd || true", check=False).strip():
        sys.exit("lspd is still running; reboot after creating the disable marker first.")

    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup_dir = args.backup_dir or tempfile.mkdtemp(prefix="hyperchanger-scope-backup-")
    os.makedirs(backup_dir, exist_ok=True)
    work_dir = tempfile.mkdtemp(prefix="hyperchanger-scope-")
    try:
        pull_db(serial, backup_dir)
        pull_db(serial, work_dir)

        db_file = os.path.join(work_dir, "modules_config.db")
        conn = sqlite3.connect(db_file)
        try:
            cur = conn.cursor()
            state = cur.execute(
                "SELECT enabled FROM modules_state WHERE module_pkg_name=? AND user_id=0",
                (MODULE_PKG,),
            ).fetchall()
            if not state:
                raise RuntimeError(
                    "HyperChanger is not registered in LSPosed DB. "
                    "Enable it in LSPosed Manager once, then redo the disable/reboot steps."
                )
            rows = cur.execute(
                "SELECT app_pkg_name FROM scope WHERE module_pkg_name=?",
                (MODULE_PKG,),
            ).fetchall()
            apps = sorted(r[0] for r in rows)
            print("Current scope entries: {} ({}...)".format(len(apps), ", ".join(apps[:5])))
            if apps == [KEEP_PKG]:
                print("Scope is already narrowed to {}; nothing to do.".format(KEEP_PKG))
                print("Backup kept at:", backup_dir)
                return 0

            cur.execute(
                "DELETE FROM scope WHERE module_pkg_name=? AND app_pkg_name<>?",
                (MODULE_PKG, KEEP_PKG),
            )
            cur.execute(
                "INSERT OR IGNORE INTO scope (module_pkg_name, app_pkg_name, user_id) "
                "VALUES (?, ?, 0)",
                (MODULE_PKG, KEEP_PKG),
            )
            if state[0][0] != 1:
                cur.execute(
                    "UPDATE modules_state SET enabled=1 WHERE module_pkg_name=? AND user_id=0",
                    (MODULE_PKG,),
                )
            conn.commit()
            cur.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            conn.close()
            conn = None
        finally:
            if conn is not None:
                conn.close()

        # Make sure sqlite folded everything into the main file before pushing it.
        for suffix in ("-wal", "-shm"):
            leftover = os.path.join(work_dir, "modules_config.db" + suffix)
            if os.path.exists(leftover):
                os.remove(leftover)

        check_conn = sqlite3.connect(db_file)
        check_rows = check_conn.execute(
            "SELECT app_pkg_name FROM scope WHERE module_pkg_name=? ORDER BY app_pkg_name",
            (MODULE_PKG,),
        ).fetchall()
        check_conn.close()
        if [r[0] for r in check_rows] != [KEEP_PKG]:
            raise RuntimeError("narrowed DB verification failed")

        stat = adb_shell(serial, "stat -c '%u %g %a' " + DB_PATH).strip().split()
        if len(stat) == 3:
            uid, gid, mode = stat
        else:
            uid, gid, mode = "0", "0", "600"

        remote_tmp = "/data/local/tmp/lsposed_modules_config.db"
        subprocess.run(
            adb_prefix(serial) + ["push", db_file, remote_tmp],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        adb_shell(
            serial,
            "set -e; "
            "cp {tmp} {db}.tmp; "
            "chown {uid}:{gid} {db}.tmp; chmod {mode} {db}.tmp; "
            "mv {db}.tmp {db}; "
            "rm -f {db}-wal {db}-shm; "
            "rm -f {tmp}".format(
                tmp=remote_tmp, db=DB_PATH, uid=uid, gid=gid, mode=mode
            ),
        )

        # Re-pull and verify on-device result.
        verify_dir = tempfile.mkdtemp(prefix="hyperchanger-scope-verify-")
        try:
            pull_db(serial, verify_dir)
            vconn = sqlite3.connect(os.path.join(verify_dir, "modules_config.db"))
            vrows = vconn.execute(
                "SELECT app_pkg_name FROM scope WHERE module_pkg_name=? ORDER BY app_pkg_name",
                (MODULE_PKG,),
            ).fetchall()
            vconn.close()
            if [r[0] for r in vrows] != [KEEP_PKG]:
                raise RuntimeError("device verification failed: {}".format(vrows))
        finally:
            shutil.rmtree(verify_dir, ignore_errors=True)

        print("Done: HyperChanger scope is now only {}.".format(KEEP_PKG))
        print("Backup of original database files:", backup_dir)
        print("Next steps:")
        print("  adb shell \"su -c 'rm -f " + DISABLE_MARKER + "'\"")
        print("  adb reboot")
        print("After reboot, check LSPosed log only loads HyperChanger for com.miui.home.")
        return 0
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as exc:
        print("ERROR:", exc, file=sys.stderr)
        sys.exit(1)
