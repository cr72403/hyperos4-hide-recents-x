# 隐藏 HyperOS 4 最近任务页的清除 X

> 在 HyperOS 4 / Android 17 上，用 **Zygisk Next + LSPosed + HyperChanger** 隐藏最近任务页底部的小圆叉（“清理任务”按钮）。
>
> 实测设备：REDMI K90 Ultra（`warsaw`）；系统：`OS4.0.11.0.XHPCNXM`；Magisk 31.1；Zygisk Next 1.5.3；LSPosed 2.2.2 (7954)；HyperChanger 1.2.3。
>
> 文末附「隐藏环境共存」方案：可把 HyperChanger 的作用域从默认 37 个已安装包收窄到只注入桌面 `com.miui.home`，避免向支付宝、微信、银行等 App 注入模块。

![隐藏前 / 隐藏后](screenshots/07-recents-x-hidden.png)

*左：底部仍有 X；右：X 已隐藏。*

![HyperChanger 设置](screenshots/04-hyperchanger-mode.png)

*HyperChanger 中的设置项「隐藏多任务界面的清除按钮」选择「不保留功能」。*

## 警告

- 解锁 Bootloader、Root、安装第三方框架/模块都有风险，可能导致无法开机或数据丢失。请先备份，并确保自己有能力用 Fastboot/Recovery 恢复。
- 本仓库只在上面列出的设备和版本上实测。不同机型、HyperOS 版本、Magisk/LSPosed 版本可能不适用。
- 这不是小米官方支持的功能。不要在有保修、支付、工作资料等重要用途的手机上直接照搬。
- 本仓库只提供说明和脚本，**不提供 APK 或模块包**；请从下方上游链接下载，并核对 SHA-256。

## 为什么之前的方案不生效

HyperOS 4 的桌面 `com.miui.home` 及其父进程由 `/system_ext/bin/hyos_spawner` 启动，它不是 zygote 子进程。旧方案（Vector v2.2 + Magisk 自带 Zygisk）只能注入 zygote，所以 HyperChanger 的桌面 Hook 始终没有加载，设置写入成功但多任务里的 X 不变。

当前组合的关键是 **Zygisk Next 1.5.3 + LSPosed 2.2.2 (7954)** 对 HyperOS Runtime 的支持：它能把 HyperChanger 的 `libhyperpatch.so` 加载到 `hyos_spawner` / 桌面进程。LSPosed 日志中应出现：

```text
Loaded HyperOS Runtime native module btm.m.os4.systemuihook (libhyperpatch.so)
```

## 前置条件

- 已解锁 Bootloader，已安装 Magisk（实测 31.1）。
- 当前能正常开机；先确认 `adb` 和 root shell 可用。
- 准备以下上游文件：

| 组件 | 版本 | 来源 | 文件名 | SHA-256 |
|---|---|---|---|---|
| HyperChanger | 1.2.3 | [ColdP/HyperChanger v1.2.3](https://github.com/ColdP/HyperChanger/releases/tag/v1.2.3) | `HyperChanger-v1.2.3.apk` | `8b2e273fa6863c3639e76a946b508802d912914a56e11a296d6cf50e37ee7c5c` |
| Zygisk Next | 1.5.3 | [LSPosed/ZygiskNext v1.5.3](https://github.com/LSPosed/ZygiskNext/releases/tag/v1.5.3) | `Zygisk-Next-1.5.3-880-22a1bf5-release.zip` | `186a0a26c9fcb895af1954b42de831433c23d72d1bd0758b986069154359db67` |
| LSPosed | 2.2.2 (7954) | [lsposed.zip](https://lsposed.zip) | `LSPosed-v2.2.2-7954.zip` | `ecbb8070ef7e8cf3b4fda7fdb0d9c514407bec2edbaa24dde984a3d61ed7e935` |

> LSPosed 2.2.2 (7954) 由 `lsposed.zip` 分发，不是 `LSPosed/LSPosed` 仓库的旧 Release。`LSPosed/LSPosed` GitHub Releases 的最新版本仍停留在 1.9.2，不支持这里的 HyperOS Runtime 注入；不要拿 1.9.2 替代。下载后请确认文件哈希与表中一致。

## 文件

```text
.
├── README.md
├── LICENSE
├── scripts/
│   ├── switch-to-lsposed.sh
│   ├── restore-vector.sh
│   └── narrow-hyperchanger-scope.py
└── screenshots/
    ├── 04-hyperchanger-mode.png
    └── 07-recents-x-hidden.png
```

- `switch-to-lsposed.sh`：手机侧 root 脚本，安装 Zygisk Next + LSPosed，关闭 Magisk 自带 Zygisk，禁用旧 Vector，并把现有 `/data/adb/lspd` 移到 `/data/adb/lspd.vector.bak.<时间戳>`。
- `restore-vector.sh`：手机侧 root 回退脚本，删除 ZN + LSPosed，重新启用 Vector，恢复最近的 `/data/adb/lspd.vector.bak.*`，并把 Magisk `zygisk` 设回 1。
- `narrow-hyperchanger-scope.py`：电脑侧脚本（需要 `adb` 和 Python 3），在 LSPosed 停止运行时修改 `/data/adb/lspd/config/modules_config.db`，把 HyperChanger 的作用域收窄为只有 `com.miui.home`。

## 安装

### 1. 准备

```bash
# 确认设备在线
adb devices

# 把两个模块包和脚本推到手机
adb push Zygisk-Next-1.5.3-880-22a1bf5-release.zip /data/local/tmp/
adb push LSPosed-v2.2.2-7954.zip /data/local/tmp/
adb push scripts/switch-to-lsposed.sh /data/local/tmp/

# 手机侧检查
adb shell su -c 'ls -l /data/local/tmp/Zygisk-Next-1.5.3-880-22a1bf5-release.zip /data/local/tmp/LSPosed-v2.2.2-7954.zip'
adb shell su -c 'ls -ld /data/adb/modules/zygisk_vector 2>/dev/null || true'
```

如果当前没有安装旧 Vector，可以直接运行脚本；脚本会跳过禁用 Vector。本文的回退脚本需要旧 Vector 模块仍在，才有完整的 Vector 回退路径。

### 2. 切换到 Zygisk Next + LSPosed

```bash
adb shell su -c 'sh /data/local/tmp/switch-to-lsposed.sh'
adb reboot
```

脚本会：

1. 用 `magisk --install-module` 安装 Zygisk Next 和 LSPosed。
2. 把 Magisk 设置里的 `zygisk` 设为 `0`，关闭 Magisk 自带 Zygisk。
3. 如果存在旧 Vector，写入 `/data/adb/modules/zygisk_vector/disable`。
4. 把现有 `/data/adb/lspd` 移动到 `/data/adb/lspd.vector.bak.<时间戳>`。

**不要同时启用 Magisk 自带 Zygisk 和 Zygisk Next。** 如果脚本中途失败，先看终端输出，不要直接重启。

### 3. 安装 LSPosed Manager

重启后，Zygisk Next 和 LSPosed 的模块目录应存在：

```bash
adb shell su -c 'ls -ld /data/adb/modules/zygisksu /data/adb/modules/zygisk_lsposed'
```

LSPosed 模块自带 Manager APK，可以这样安装：

```bash
adb shell su -c 'cp /data/adb/modules/zygisk_lsposed/manager.apk /data/local/tmp/LSPosedManager.apk'
adb install -r /data/local/tmp/LSPosedManager.apk
```

如果系统已自动出现 LSPosed 管理器入口，可以跳过。

### 4. 启用 HyperChanger 并设置

1. 打开 **LSPosed Manager → 模块**，启用 **HyperChanger**。
2. 重启手机。
3. 打开 **HyperChanger → 多任务**，把「隐藏多任务界面的清除按钮」设为 **「不保留功能」**。
   - 对应设置项：`home_recents_clear_mode=2`。
   - 可选值：`0` 不隐藏，`1` 保留功能，`2` 不保留功能。
4. 再重启一次，打开最近任务。

> HyperChanger 的 `META-INF/xposed/scope.list` 声明了 58 个包，并在 `META-INF/xposed/module.prop` 中设置了 `staticScope=true`；本机 LSPosed DB 实际写入了其中已安装的 37 个包。LSPosed Manager 不允许编辑静态作用域，所以不要尝试在 Manager 里手动只勾 `com.miui.home`。如果你需要把作用域收窄，请看下一节。LSPosed 日志里其他系统组件（如相机、控制中心）的 Hook 报错与隐藏 X 无关，只要系统能正常开机和使用即可。

## 可选：收窄作用域（与隐藏环境共存）

HyperChanger 默认的静态作用域包含 `com.eg.android.AlipayGphone`、`com.tencent.mm`、`cmb.pb`、`com.google.android.gms`、`system` 等敏感进程。如果这台手机同时做了 root/环境隐藏（面向银行、支付、政务类 App），向这些 App 注入 Xposed 模块本身就是明显的检测点。

实测可以把作用域收窄到只剩桌面 `com.miui.home`，并且重启后不会回弹：

- 只保留 `scope` 表中 `btm.m.os4.systemuihook → com.miui.home` 一条记录；
- 重启后 LSPosed 日志只向 `com.miui.home` 加载 `libhyperpatch.so` / `libhyperchanger_dock.so` / `libhyperchanger_folder.so`；
- 最近任务底部的 X 仍然隐藏，支付宝/建行/学信网进程里没有 LSPosed/HyperChanger 痕迹。

步骤（LSPosed 模块禁用后 daemon 不运行，才能安全改库）：

```bash
# 1. 禁用 LSPosed 模块并重启
adb shell "su -c 'touch /data/adb/modules/zygisk_lsposed/disable'"
adb reboot
# 等手机启动完成

# 2. 收窄作用域（自动备份原 DB，修改并回读校验）
python3 scripts/narrow-hyperchanger-scope.py

# 3. 重新启用 LSPosed 并重启
adb shell "su -c 'rm -f /data/adb/modules/zygisk_lsposed/disable'"
adb reboot
```

脚本会先在电脑上备份原始数据库，检查 LSPosed 确实处于禁用状态且 `lspd` 没在运行，然后删除多余的 `scope` 记录、把 `com.miui.home` 保留下来，checkpoint 后推回设备并回读校验；如果作用域已经是只有 `com.miui.home`，会直接退出不做修改。

> 注意：如果之后更新/重装 HyperChanger、重装 LSPosed 或重置 LSPosed 的作用域配置，LSPosed 可能按 `scope.list` 重新写入 37 个已安装包；此时重新执行上面的步骤即可。修改前请保留数据库备份。

## 验证

### 1. 多任务界面

打开最近任务，底部的小圆叉应消失。

### 2. 检查模块是否加载

```bash
adb shell "su -c 'grep -i \"Loaded HyperOS Runtime\" /data/adb/lspd/log/verbose_*.log | tail -20'"
```

日志中应出现 `Loaded HyperOS Runtime native module btm.m.os4.systemuihook (libhyperpatch.so)`，通常还会同时看到 `libhyperchanger_dock.so` 和 `libhyperchanger_folder.so`；它的 UID/PID 应对应 `com.miui.home`。收窄作用域后，日志里不应再出现其他 App 加载 HyperChanger 的记录。

如果日志里没有 `Loaded HyperOS Runtime`，说明桌面进程没有加载 HyperChanger，先检查：

- LSPosed Manager 中 HyperChanger 是否已启用；
- Magisk 的 `zygisk` 是否为 `0`，ZN 是否在运行；
- 是否使用了支持 HyperOS Runtime 的 ZN 1.5.x + LSPosed 2.2.2 (7954)；
- 旧 Vector 是否已禁用（`/data/adb/modules/zygisk_vector/disable` 是否存在）。

### 3. 日志里仍有的其他报错

本次测试中，LSPosed 日志里能看到相机的 `contexthub`、`systemui`、控制中心等其他 Hook 报错。它们与隐藏 X 无关，系统可以正常开机；如果你的系统依赖这些功能，请按自己的需求测试后再保留。

## 回退

### 只恢复 X 按钮

在 HyperChanger 里把「隐藏多任务界面的清除按钮」改回「不隐藏」（`home_recents_clear_mode=0`），或者禁用 HyperChanger 模块，然后重启。

### 完整回退到旧 Vector

需要旧 Vector 模块仍在 `/data/adb/modules/zygisk_vector`，且 `/data/adb/lspd.vector.bak.*` 备份存在。

```bash
adb push scripts/restore-vector.sh /data/local/tmp/
adb shell su -c 'sh /data/local/tmp/restore-vector.sh'
adb reboot
```

脚本会删除 `zygisk_lsposed` 和 `zygisksu`，重新启用 Vector，恢复 `/data/adb/lspd`，并把 Magisk `zygisk` 设回 `1`。如果找不到 `/data/adb/lspd.vector.bak.*`，脚本会在删除模块前中止，避免留下半套框架。

### 如果无法开机

使用 Magisk 的安全模式或在 Recovery 中禁用/移除模块。不要在不懂后果的情况下清空 `/data/adb`。本仓库没有修改系统分区、boot 镜像或数据分区；但第三方框架仍有导致开机失败的风险。

## 设计取舍 / 已知限制

- 这里使用的是 HyperChanger 的「不保留功能」模式；它会把清除按钮完全隐藏，而不是保留一个可点击的清理入口。
- HyperChanger 的静态作用域默认较宽（`scope.list` 声明 58 个包，本机 LSPosed DB 写入 37 个已安装包）；LSPosed Manager 不允许直接编辑静态作用域。可以按「可选：收窄作用域」一节，在 LSPosed 停止运行时修改 `modules_config.db` 的 `scope` 表，只保留 `com.miui.home`。已实测重启后不回弹；但更新/重装模块或重置 LSPosed 配置后可能需要重新收窄。
- HyperOS 4 的 `hyos_spawner` 运行时与标准 Zygote 注入不同，Vector v2.2 + Magisk Zygisk 的组合在这台设备上已验证无效。
- 本仓库不包含 HyperChanger 源码或 APK；仅记录已验证的安装/回退路径和现象。

## 致谢

- [HyperChanger](https://github.com/ColdP/HyperChanger)（`btm.m.os4.systemuihook`）
- [Zygisk Next](https://github.com/LSPosed/ZygiskNext)
- [LSPosed](https://github.com/LSPosed/LSPosed) 及其 HyperOS Runtime 支持

本仓库的文档和脚本以 MIT License 发布；上游项目的版权与许可以各自仓库为准。
