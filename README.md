# Node Preset by Daniel

**Save selected nodes as global presets, insert them in any file with one click.**

An add-on for Blender 5.0+. If you keep rebuilding the same node chains — for example Diffuse BSDF + Color Ramp + RGB-to-Shader for toon shading — this saves you the repetition.

## Features

- **Bilingual UI** — Chinese / English, switchable with one click from the button at the top of the panel, or set the default in Preferences.
- **Global storage** — presets are stored as JSON in the extension user directory, not inside the `.blend` file. They work across files, sessions, and (with backup) machines.
- **One-click insert** — click a preset name and the nodes land at your cursor with internal links and input default values restored.
- **Notes** — add a note to each preset (emoji supported, e.g. `Toon base`).
- **Rename / delete confirm** — deleting asks for confirmation; renaming updates the file too.
- **Backup / restore** — pack all presets into a zip, or restore from a backup zip.
- **Custom path** — set the preset directory in Preferences.
- **Engine aware** — records the render engine and tree type. Nodes that only work in a specific engine (e.g. Shader to RGB, Eevee only) warn you but still insert.
- **Wire fidelity** — sockets are matched by stable identifier plus name fallback, so links stay intact even with many nodes. Failures are reported clearly instead of failing silently.

## Installation

1. Download the latest `node_preset_lite_X.Y.Z.zip`.
2. In Blender: `Edit > Preferences > Get Extensions`.
3. Click the menu in the top right corner, choose **Install from Disk**.
4. Select the zip and enable the add-on.

## Usage

1. In the node editor, box-select the nodes you want to keep (including the links between them).
2. Press `N` to open the sidebar, go to the **Node Preset** tab, type a name, click **Save as Preset**.
3. In any file later, place your cursor and click the preset name to insert.

## Where presets are stored

Presets live in the extension user directory as one JSON file per preset:

```
<user dir>/.../extensions/user/node_preset_lite/presets/
```

You can change this in `Edit > Preferences > Extensions > Daniel's Node Preset > Preset path`.

Note: changing the path does not move existing presets — copy the old JSON files to the new folder manually.

## Notes

- Inserted nodes are standalone (easy to tweak individually). The add-on does not auto-connect them to the material output.
- Preset JSON is separate from the code, so updating the add-on never touches your saved presets.
- Back up the `presets/` folder before uninstalling the extension.

## Support

Found a bug? Please open an issue and include:

- your Blender version
- the node type involved
- what you expected vs what happened

## License

GPL-3.0-or-later.

---

# 中文说明

**保存节点选择为全局预设，跨文件一键插入。**

适用于 Blender 5.0+。如果你每次都要手搭同一套节点链（比如三渲二的「漫射 BSDF + 颜色渐变 + RGB 转着色器」），这个扩展能省掉这些重复劳动。

## 功能

- **中英双语** — 支持中文 / English 一键切换（面板顶部按钮，或在偏好设置里设默认语言）
- **全局存储** — 预设以 JSON 存在扩展用户目录，不绑定 `.blend` 文件，跨文件、跨会话可用
- **一键插入** — 点预设名，节点落在光标处，内部连线与输入默认值一并还原
- **备注** — 每个预设可加备注（支持 emoji）
- **重命名 / 删除确认** — 删除会二次确认，重命名同步更新文件
- **备份 / 恢复** — 打包成 zip，或从备份 zip 恢复
- **自定义路径** — 在偏好设置里修改预设目录
- **引擎感知** — 记录渲染引擎与树类型；仅特定引擎生效的节点（如着色器转 RGB 仅 Eevee）会警告但仍插入
- **连线保真** — socket 用稳定 identifier + 名称 fallback 匹配，节点多也不断线；失败会明确上报

## 安装

1. 下载最新的 `node_preset_lite_X.Y.Z.zip`
2. Blender 里：`编辑 > 偏好设置 > 获取扩展`
3. 点右上角菜单，选 **从磁盘安装**
4. 选中 zip，启用扩展

## 使用方法

1. 节点编辑器里框选要保存的节点（含它们之间的连线）
2. 按 `N` 打开侧栏，切到 **节点预设** 标签页，填名字，点 **保存为预设**
3. 以后在任意文件，光标定位后点预设名即可插入

## 预设存储位置

```
<用户目录>/.../extensions/user/node_preset_lite/presets/
```

可在 `编辑 > 偏好设置 > 扩展` 里修改保存路径（改路径不会自动搬运旧预设，需手动复制 JSON 文件）。

## 注意

- 插入的是散开独立节点（方便逐个微调），不会自动接到材质输出
- 预设 JSON 与代码分离，更新扩展不影响已有预设
- 卸载扩展前请先备份 `presets/` 文件夹

## 问题反馈

遇到 bug 请提 issue，附上：Blender 版本、涉及的节点类型、期望 vs 实际现象。

## 许可

GPL-3.0-or-later
