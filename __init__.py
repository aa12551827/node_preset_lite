# Node Preset by Daniel - 全局节点预设
# 保存节点编辑器里的选中节点为 JSON 预设，存到扩展用户目录，
# 任意 .blend 文件均可一键插入。Blender 5.0+ 扩展。
#
# v1.4.0
#   - 新增中英双语界面，支持一键切换
#     * 偏好设置里可设默认语言（中文 / English）
#     * 面板顶部「语言」行有切换按钮，点一下即在 中文 ⇄ English 之间切换
#     * 面板文字、提示消息(report)、弹窗标题全部跟随语言
#     * 侧栏标签与面板标题为品牌名（Daniel / Node Preset 节点预设），固定不随语言变
# v1.3.3
#   - 修复提交到官方平台时 manifest tags 不合规的问题
#     tags 由 ["Workflow","Nodes"] 改为平台白名单内的 ["Node","Material"]
# v1.3.2
#   - 修复节点多了之后保存再插入时部分连线断开的 bug
#     原因：之前连线重建只按 Socket.name 查找，name 可能被翻译/改名
#           导致 Blender 找不到对应 socket，链接静默失败
#     修复：序列化同时存 .name 和 .identifier；
#           反序列化三重 fallback（name → identifier → 遍历）
#           失败时明确 report 原因，便于后续排查
#           兼容 v1.3.1 及更早预设（无 identifier 字段会自动 fallback）
# v1.3.1
#   - 改名：显示名 / 产品名统一为「Daniel 的节点预设」
#     - 扩展 id 保持 node_preset_lite 不变，覆盖安装即可，预设不丢
# v1.3.0
#   - 偏好设置可自定义预设保存路径
#   - 面板新增「关于 / 使用说明」区
# v1.2.0
#   - 删除预设增加二次确认弹窗
#   - 支持预设重命名 / 备注 / 重复插入级联错开
#   - 一键备份 / 从备份恢复（zip）
#   - 引擎相关节点处理：保存时记录渲染引擎与节点树类型；
#     插入时校验树类型、对仅特定引擎生效的节点给出警告

import bpy
import os
import json
import glob
import zipfile
import datetime

# 同一预设重复插入时的级联计数器（会话内有效）
NPL_INSERT_COUNT = {}

# Blender 的 Eevee 引擎标识集合
EEVEE_ENGINES = {"BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"}
# 已知「仅特定渲染引擎可用/生效」的节点（bl_idname -> 需要出现的引擎集合）
# 后续遇到新的引擎相关节点，往这里加即可
ENGINE_SPECIFIC_NODES = {
    "ShaderNodeShaderToRGB": EEVEE_ENGINES,
}


# ----------------------------------------------------------------
# 国际化（i18n）：中英双语，可一键切换
# 用法：t("key", name="xxx")  ->  按当前语言返回格式化后的文本
# ----------------------------------------------------------------
I18N = {
    # ---- 面板 ----
    "lang_label": {"zh": "语言", "en": "Language"},
    "switch_to": {"zh": "English", "en": "中文"},   # 按钮显示"切换到另一种语言"
    "save_section": {"zh": "保存选中节点", "en": "Save Selected Nodes"},
    "name": {"zh": "名称", "en": "Name"},
    "note": {"zh": "备注", "en": "Note"},
    "save_btn": {"zh": "保存为预设", "en": "Save as Preset"},
    "saved_list": {"zh": "已保存预设（跨文件可用）", "en": "Saved Presets (available in any file)"},
    "no_preset": {"zh": "（暂无预设）", "en": "(No presets yet)"},
    "note_prefix": {"zh": "   备注: ", "en": "   Note: "},
    "backup_section": {"zh": "备份 / 恢复", "en": "Backup / Restore"},
    "backup_btn": {"zh": "一键备份", "en": "Backup"},
    "restore_btn": {"zh": "从备份恢复", "en": "Restore"},
    "storage_hint": {
        "zh": "预设存于扩展用户目录，重启/换文件均可用",
        "en": "Presets live in the extension user directory and persist across files",
    },
    "about_title": {"zh": "关于 / 使用说明", "en": "About / How to Use"},
    "maintainer": {"zh": "维护者：Blender-Daniel", "en": "Maintainer: Blender-Daniel"},
    "step1": {
        "zh": "1. 框选要复用的节点(含连线)，点「保存为预设」起名保存",
        "en": "1. Box-select the nodes to reuse (with links), click Save as Preset and name it",
    },
    "step2": {
        "zh": "2. 换任意文件，按 N 打开本面板，点预设名即插入到光标处",
        "en": "2. In any file, press N to open this panel, click a preset name to insert at cursor",
    },
    "step3": {
        "zh": "3. 可改备注、重命名、删除（删除有二次确认）",
        "en": "3. Edit notes, rename, delete (delete asks for confirmation)",
    },
    "step4": {
        "zh": "4. 更新/换电脑前点「一键备份」；预设存用户目录，跨文件可用",
        "en": "4. Click Backup before updating or switching machines; presets persist across files",
    },
    # ---- 偏好设置 ----
    "prefs_language": {"zh": "界面语言", "en": "UI Language"},
    "prefs_language_desc": {"zh": "面板显示语言（面板顶部按钮也可一键切换）",
                             "en": "Panel display language (the button at the panel top toggles it too)"},
    "prefs_path": {"zh": "预设保存路径", "en": "Preset Path"},
    "prefs_path_desc": {
        "zh": "自定义预设存储目录（留空则使用扩展默认用户目录）",
        "en": "Custom preset directory (leave empty to use the default extension user directory)",
    },
    "prefs_path_hint": {
        "zh": "留空 = 使用扩展默认用户目录（跨文件持久）；修改路径后，原有预设需手动复制到新路径",
        "en": "Leave empty = default extension user directory (persists across files). "
              "After changing the path, copy existing presets over manually",
    },
    # ---- 弹窗 ----
    "dlg_new_name": {"zh": "新名称", "en": "New Name"},
    "dlg_note": {"zh": "备注", "en": "Note"},
    "dlg_note_desc": {"zh": "预设备注，可填表情或说明文字",
                      "en": "Preset note, emoji or a short description"},
    "dlg_pick_zip": {"zh": "选择备份 zip 文件", "en": "Select a backup zip file"},
    # ---- 提示消息（report）----
    "info_lang_switched": {"zh": "界面语言已切换为中文", "en": "Language switched to English"},
    "err_node_editor": {
        "zh": "请在节点编辑器（着色/几何/合成）中使用",
        "en": "Use this in a node editor (shader / geometry / compositing)",
    },
    "err_no_selection": {"zh": "请先选中要保存的节点", "en": "Select the nodes you want to save first"},
    "err_save_failed": {"zh": "保存失败: {err}", "en": "Save failed: {err}"},
    "info_saved": {"zh": "已保存预设: {name}", "en": "Preset saved: {name}"},
    "err_node_editor_short": {"zh": "请在节点编辑器中使用", "en": "Use this in a node editor"},
    "err_file_missing": {"zh": "预设文件不存在", "en": "Preset file not found"},
    "err_read_failed": {"zh": "读取失败: {err}", "en": "Read failed: {err}"},
    "err_tree_mismatch": {
        "zh": "该预设为 {tree} 节点，当前不是对应节点树，无法插入",
        "en": "This preset is for {tree} nodes; the current tree does not match",
    },
    "warn_engine": {
        "zh": "注意：含仅特定引擎生效的节点({nodes})，当前引擎 {engine} 下可能不计算，建议在对应引擎使用",
        "en": "Note: contains engine-specific nodes ({nodes}); they may not evaluate under "
              "the current engine {engine}",
    },
    "info_inserted": {
        "zh": "已插入预设 {name}（{count} 个节点，连线 {links} 条）",
        "en": "Inserted preset {name} ({count} nodes, {links} links)",
    },
    "warn_node_failed": {
        "zh": "{count} 个节点未能创建：{names}",
        "en": "{count} nodes could not be created: {names}",
    },
    "warn_link_failed": {
        "zh": "⚠ {count} 条连线失败：{detail}{more}",
        "en": "⚠ {count} links failed: {detail}{more}",
    },
    "more_links": {"zh": "（还有 {count} 条失败未显示）", "en": "({count} more failures not shown)"},
    "info_deleted": {"zh": "已删除预设: {name}", "en": "Preset deleted: {name}"},
    "err_delete_failed": {"zh": "删除失败: {err}", "en": "Delete failed: {err}"},
    "err_empty_name": {"zh": "名称不能为空", "en": "Name cannot be empty"},
    "info_renamed": {"zh": "已重命名为: {name}", "en": "Renamed to: {name}"},
    "err_rename_failed": {"zh": "重命名失败: {err}", "en": "Rename failed: {err}"},
    "info_note_updated": {"zh": "备注已更新", "en": "Note updated"},
    "err_note_failed": {"zh": "备注保存失败: {err}", "en": "Failed to save note: {err}"},
    "err_no_backup": {"zh": "没有可备份的预设", "en": "No presets to back up"},
    "err_backup_failed": {"zh": "备份失败: {err}", "en": "Backup failed: {err}"},
    "info_backed_up": {"zh": "已备份 {count} 个预设到 {path}", "en": "Backed up {count} presets to {path}"},
    "err_select_zip": {"zh": "请选择备份 zip 文件", "en": "Select a backup zip file"},
    "err_restore_failed": {"zh": "恢复失败: {err}", "en": "Restore failed: {err}"},
    "info_restored": {
        "zh": "已恢复到 {path}（当前共 {count} 个预设）",
        "en": "Restored to {path} ({count} presets total)",
    },
    # ---- 连线失败明细（place_preset 内部）----
    "fail_endpoint_missing": {"zh": "端点节点缺失(from={frm} to={to})",
                               "en": "Endpoint node missing (from={frm} to={to})"},
    "fail_output_socket": {"zh": "输出 socket 未找到: {node}.{socket}",
                            "en": "Output socket not found: {node}.{socket}"},
    "fail_input_socket": {"zh": "输入 socket 未找到: {node}.{socket}",
                           "en": "Input socket not found: {node}.{socket}"},
    "fail_link": {"zh": "连线失败 {frm}→{to}: {err}", "en": "Link failed {frm}->{to}: {err}"},
}


def get_lang():
    """当前界面语言：从偏好设置读取，取不到则回落中文。"""
    try:
        prefs = bpy.context.preferences.addons.get(__name__)
        if prefs and prefs.preferences:
            return prefs.preferences.language or "zh"
    except Exception:
        pass
    return "zh"


def set_lang(v):
    """写入偏好设置中的界面语言。"""
    try:
        prefs = bpy.context.preferences.addons.get(__name__)
        if prefs and prefs.preferences:
            prefs.preferences.language = v
    except Exception:
        pass


def t(key, **kwargs):
    """按当前语言取文本；支持 {占位符} 格式化。"""
    entry = I18N.get(key)
    if not entry:
        return key
    lang = get_lang()
    s = entry.get(lang) or entry.get("en") or entry.get("zh") or key
    if kwargs:
        try:
            s = s.format(**kwargs)
        except Exception:
            pass
    return s


# ----------------------------------------------------------------
# 存储路径优先级：
#   1) 偏好设置里的自定义路径
#   2) 扩展用户目录（跨文件持久，由 Blender 管理）
#   3) 脚本目录下的 presets/（兜底）
# ----------------------------------------------------------------
def get_presets_dir():
    # 1) 偏好设置中的自定义路径
    try:
        prefs = bpy.context.preferences.addons.get(__name__)
        if prefs and prefs.preferences:
            custom = (prefs.preferences.preset_path or "").strip()
            if custom:
                d = bpy.path.abspath(custom)
                d = os.path.normpath(d)
                os.makedirs(d, exist_ok=True)
                return d
    except Exception:
        pass
    # 2) 扩展用户目录（跨文件持久）
    try:
        import bpy.utils
        if hasattr(bpy.utils, "extension_path_user"):
            p = bpy.utils.extension_path_user(__name__, path="presets", create=True)
            if p:
                return p
    except Exception:
        pass
    # 3) 脚本目录下的 presets/
    d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "presets")
    try:
        os.makedirs(d, exist_ok=True)
    except Exception:
        pass
    return d


def load_preset_data(fp):
    try:
        with open(fp, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


# ----------------------------------------------------------------
# 序列化：把一个节点的属性 + 输入默认值 + (颜色渐变特殊处理) 抽成普通 dict
# ----------------------------------------------------------------
SKIP_PROPS = ("rna_type", "location", "name", "select", "parent", "dimensions")


def _is_simple_value(v):
    if isinstance(v, str):
        return True
    if isinstance(v, bool):
        return True
    if isinstance(v, (int, float)):
        return True
    if hasattr(v, "__len__") and not isinstance(v, str):
        # 数组（颜色/向量）转成 list
        try:
            list(v)
            return True
        except Exception:
            return False
    return False


def serialize_node(node, uid):
    data = {
        "uid": uid,
        "bl_idname": node.bl_idname,
        "location": [node.location.x, node.location.y],
        "label": node.label or "",
        "props": {},
        "inputs": {},
    }
    # 通用属性（FLOAT/INT/BOOL/ENUM/STRING/向量/颜色）
    for p in node.bl_rna.properties:
        pid = p.identifier
        if pid in SKIP_PROPS or p.is_readonly:
            continue
        if p.type in ("POINTER", "COLLECTION"):
            continue
        try:
            v = getattr(node, pid)
        except Exception:
            continue
        if _is_simple_value(v):
            try:
                data["props"][pid] = list(v) if (hasattr(v, "__len__") and not isinstance(v, str)) else v
            except Exception:
                pass
    # 颜色渐变（ColorRamp / ShaderNodeValToRGB）
    if hasattr(node, "color_ramp") and node.color_ramp is not None:
        cr = node.color_ramp
        data["color_ramp"] = {
            "color_mode": cr.color_mode,
            "elements": [{"position": e.position, "color": list(e.color)} for e in cr.elements],
        }
    # 输入默认值
    for s in node.inputs:
        if not s.enabled:
            continue
        if not hasattr(s, "default_value"):
            continue
        try:
            dv = s.default_value
            if hasattr(dv, "__len__") and not isinstance(dv, str):
                data["inputs"][s.identifier] = list(dv)
            else:
                data["inputs"][s.identifier] = dv
        except Exception:
            pass
    return data


def serialize_selection(tree, nodes):
    uid = {n: i for i, n in enumerate(nodes)}
    nodes_data = [serialize_node(n, uid[n]) for n in nodes]
    links = []
    for l in tree.links:
        if l.from_node in uid and l.to_node in uid:
            # 同时存 .name 和 .identifier：name 可能被翻译/改名，
            # 但 identifier 永远稳定（v1.3.2 起）
            links.append({
                "from": uid[l.from_node],
                "from_socket": l.from_socket.name,
                "from_socket_id": l.from_socket.identifier,
                "to": uid[l.to_node],
                "to_socket": l.to_socket.name,
                "to_socket_id": l.to_socket.identifier,
            })
    return {"nodes": nodes_data, "links": links}


# ----------------------------------------------------------------
# 反序列化：在目标树里重建节点 + 连线
# 返回 dict：node_count / link_ok / link_fail / failed_nodes
# ----------------------------------------------------------------
def place_preset(tree, context, data, offset=(0.0, 0.0)):
    cursor = (0.0, 0.0)
    try:
        cl = context.space_data.cursor_location
        if cl is not None:
            cursor = (cl.x, cl.y)
    except Exception:
        pass

    xs = [n["location"][0] for n in data["nodes"]]
    ys = [n["location"][1] for n in data["nodes"]]
    min_x, min_y = (min(xs), min(ys)) if xs else (0.0, 0.0)

    new_nodes = {}
    created = []
    failed = []
    for nd in data["nodes"]:
        try:
            node = tree.nodes.new(nd["bl_idname"])
        except Exception as e:
            failed.append(nd.get("bl_idname", "?"))
            print("[NodePreset] cannot create node", nd.get("bl_idname"), e)
            continue
        node.location = (
            cursor[0] + nd["location"][0] - min_x + offset[0],
            cursor[1] + nd["location"][1] - min_y + offset[1],
        )
        if nd.get("label"):
            node.label = nd["label"]

        # 通用属性
        for k, v in nd.get("props", {}).items():
            try:
                if hasattr(v, "__len__") and not isinstance(v, str):
                    setattr(node, k, list(v))
                else:
                    setattr(node, k, v)
            except Exception:
                pass

        # 颜色渐变
        cr_data = nd.get("color_ramp")
        if cr_data and hasattr(node, "color_ramp") and node.color_ramp:
            cr = node.color_ramp
            try:
                cr.color_mode = cr_data.get("color_mode", cr.color_mode)
            except Exception:
                pass
            els = cr_data.get("elements", [])
            if els:
                while len(cr.elements) > 1:
                    cr.elements.remove(cr.elements[-1])
                cr.elements[0].position = els[0]["position"]
                try:
                    cr.elements[0].color = els[0]["color"]
                except Exception:
                    pass
                for e in els[1:]:
                    try:
                        ne = cr.elements.new(e["position"])
                        ne.color = e["color"]
                    except Exception:
                        pass

        # 输入默认值
        for sname, val in nd.get("inputs", {}).items():
            if sname not in node.inputs:
                continue
            try:
                dv = node.inputs[sname].default_value
                if hasattr(dv, "__len__") and not isinstance(dv, str):
                    # 颜色/向量必须整体赋值，原地修改不生效
                    node.inputs[sname].default_value = list(val)
                else:
                    node.inputs[sname].default_value = val
            except Exception:
                pass

        new_nodes[nd["uid"]] = node
        created.append(node)

    # 连线（仅重建预设内部的连接）
    # 三重 fallback：先按 .name，找不到再按 .identifier，最后遍历匹配（兼容老预设 / 重命名 socket）
    def _find_socket(sockets, name, identifier):
        if not sockets:
            return None
        try:
            s = sockets.get(name)
            if s is not None:
                return s
        except Exception:
            pass
        if identifier:
            for s in sockets:
                if s.identifier == identifier:
                    return s
        # 终极：按 name 完全遍历（应对同时缺失 identifier 的极端情况）
        for s in sockets:
            if s.name == name:
                return s
        return None

    link_ok = 0
    link_fail = []
    for lk in data.get("links", []):
        f = new_nodes.get(lk["from"])
        t_ = new_nodes.get(lk["to"])
        if not f or not t_:
            link_fail.append(t("fail_endpoint_missing", frm=lk.get("from"), to=lk.get("to")))
            continue
        fs = _find_socket(f.outputs, lk.get("from_socket", ""), lk.get("from_socket_id", ""))
        ts = _find_socket(t_.inputs, lk.get("to_socket", ""), lk.get("to_socket_id", ""))
        if not fs:
            link_fail.append(t("fail_output_socket", node=f.name, socket=lk.get("from_socket", "")))
            continue
        if not ts:
            link_fail.append(t("fail_input_socket", node=t_.name, socket=lk.get("to_socket", "")))
            continue
        try:
            tree.links.new(fs, ts)
            link_ok += 1
        except Exception as e:
            link_fail.append(t("fail_link", frm=f.name, to=t_.name, err=e))

    # 选中新插入的节点
    for n in tree.nodes:
        n.select = False
    for n in created:
        n.select = True
    if created:
        tree.nodes.active = created[0]
    return {
        "node_count": len(created),
        "link_ok": link_ok,
        "link_fail": link_fail,
        "failed_nodes": failed,
    }


# ----------------------------------------------------------------
# 算子
# ----------------------------------------------------------------
class NODE_OT_ToggleLanguage(bpy.types.Operator):
    """一键切换面板语言（中文 ⇄ English）"""
    bl_idname = "node.npl_toggle_language"
    bl_label = "Toggle UI Language"
    bl_options = {"REGISTER"}

    def execute(self, context):
        new_lang = "en" if get_lang() == "zh" else "zh"
        set_lang(new_lang)
        # 刷新所有区域，让面板立即重绘
        try:
            for area in context.screen.areas:
                area.tag_redraw()
        except Exception:
            pass
        # 注意：此时语言已切换，t() 返回的是"切换后"语言的提示
        self.report({"INFO"}, t("info_lang_switched"))
        return {"FINISHED"}


class NODE_OT_SavePreset(bpy.types.Operator):
    bl_idname = "node.save_preset"
    bl_label = "Save Selected Nodes as Preset"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        tree = getattr(context.space_data, "edit_tree", None)
        if tree is None:
            self.report({"ERROR"}, t("err_node_editor"))
            return {"CANCELLED"}
        selected = [n for n in tree.nodes if n.select]
        if not selected:
            self.report({"ERROR"}, t("err_no_selection"))
            return {"CANCELLED"}
        name = (context.scene.npl_preset_name or "").strip()
        if not name:
            name = "preset_%d" % (len(glob.glob(os.path.join(get_presets_dir(), "*.json"))) + 1)
        # 避免覆盖：同名则加序号
        base = name
        fp = os.path.join(get_presets_dir(), base + ".json")
        i = 1
        while os.path.exists(fp):
            i += 1
            fp = os.path.join(get_presets_dir(), "%s_%d.json" % (base, i))
        data = serialize_selection(tree, selected)
        data["name"] = os.path.splitext(os.path.basename(fp))[0]
        data["tree_type"] = tree.bl_idname
        data["render_engine"] = getattr(context.scene.render, "engine", "")
        data["note"] = (context.scene.npl_preset_note or "").strip()
        try:
            with open(fp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            self.report({"ERROR"}, t("err_save_failed", err=e))
            return {"CANCELLED"}
        self.report({"INFO"}, t("info_saved", name=data["name"]))
        # 清空备注框，名称保留以便连续保存类似预设
        context.scene.npl_preset_note = ""
        return {"FINISHED"}


class NODE_OT_PlacePreset(bpy.types.Operator):
    bl_idname = "node.place_preset"
    bl_label = "Insert Preset"
    bl_options = {"REGISTER", "UNDO"}
    preset_path: bpy.props.StringProperty()

    def execute(self, context):
        tree = getattr(context.space_data, "edit_tree", None)
        if tree is None:
            self.report({"ERROR"}, t("err_node_editor_short"))
            return {"CANCELLED"}
        if not self.preset_path or not os.path.exists(self.preset_path):
            self.report({"ERROR"}, t("err_file_missing"))
            return {"CANCELLED"}
        try:
            with open(self.preset_path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            self.report({"ERROR"}, t("err_read_failed", err=e))
            return {"CANCELLED"}

        # 节点树类型校验：着色预设不能插到几何/合成树
        if data.get("tree_type") and data["tree_type"] != tree.bl_idname:
            self.report({"ERROR"}, t("err_tree_mismatch", tree=data["tree_type"]))
            return {"CANCELLED"}

        msgs = []
        level = "INFO"
        cur_engine = getattr(context.scene.render, "engine", "")

        # 引擎相关节点提示
        spec = [
            nd["bl_idname"]
            for nd in data.get("nodes", [])
            if nd["bl_idname"] in ENGINE_SPECIFIC_NODES
            and cur_engine not in ENGINE_SPECIFIC_NODES[nd["bl_idname"]]
        ]
        if spec:
            msgs.append(t("warn_engine", nodes=", ".join(sorted(set(spec))), engine=cur_engine))
            level = "WARNING"

        # 同一预设每次点击都生成新的一组，并级联错开避免完全重叠
        pname = data.get("name", os.path.splitext(os.path.basename(self.preset_path))[0])
        cnt = NPL_INSERT_COUNT.get(pname, 0) + 1
        NPL_INSERT_COUNT[pname] = cnt
        offset = ((cnt - 1) * 60.0, -((cnt - 1) * 40.0))
        result = place_preset(tree, context, data, offset)
        n = result["node_count"]
        failed = result["failed_nodes"]
        link_ok = result["link_ok"]
        link_fail = result["link_fail"]

        msgs.append(t("info_inserted", name=pname, count=n, links=link_ok))
        if failed:
            msgs.append(t("warn_node_failed", count=len(failed), names=", ".join(sorted(set(failed)))))
            level = "WARNING"
        if link_fail:
            # 只报告前 3 条，避免刷屏
            tail = "；".join(link_fail[:3]) if get_lang() == "zh" else "; ".join(link_fail[:3])
            more = t("more_links", count=len(link_fail) - 3) if len(link_fail) > 3 else ""
            msgs.append(t("warn_link_failed", count=len(link_fail), detail=tail, more=more))
            level = "WARNING"

        self.report({level}, "；".join(msgs) if get_lang() == "zh" else "; ".join(msgs))
        return {"FINISHED"}


class NODE_OT_DeletePreset(bpy.types.Operator):
    bl_idname = "node.delete_preset"
    bl_label = "Delete Preset"
    bl_options = {"REGISTER", "UNDO"}
    preset_path: bpy.props.StringProperty()

    def invoke(self, context, event):
        # 二次确认弹窗
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        if self.preset_path and os.path.exists(self.preset_path):
            try:
                name = os.path.splitext(os.path.basename(self.preset_path))[0]
                os.remove(self.preset_path)
                NPL_INSERT_COUNT.pop(name, None)
                self.report({"INFO"}, t("info_deleted", name=name))
            except Exception as e:
                self.report({"ERROR"}, t("err_delete_failed", err=e))
                return {"CANCELLED"}
        return {"FINISHED"}


class NODE_OT_RenamePreset(bpy.types.Operator):
    bl_idname = "node.rename_preset"
    bl_label = "Rename Preset"
    bl_options = {"REGISTER", "UNDO"}
    preset_path: bpy.props.StringProperty()
    new_name: bpy.props.StringProperty(name="New Name", description="New name for the preset")

    def draw(self, context):
        # 自定义弹窗布局，让标题跟随界面语言
        self.layout.prop(self, "new_name", text=t("dlg_new_name"))

    def invoke(self, context, event):
        # 预填当前名称
        if self.preset_path and os.path.exists(self.preset_path):
            d = load_preset_data(self.preset_path)
            self.new_name = d.get("name", os.path.splitext(os.path.basename(self.preset_path))[0])
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        if not self.preset_path or not os.path.exists(self.preset_path):
            self.report({"ERROR"}, t("err_file_missing"))
            return {"CANCELLED"}
        new_name = (self.new_name or "").strip()
        if not new_name:
            self.report({"ERROR"}, t("err_empty_name"))
            return {"CANCELLED"}
        d = os.path.dirname(self.preset_path)
        new_fp = os.path.join(d, new_name + ".json")
        # 目标名已存在且不是自己，则加序号
        if os.path.exists(new_fp) and os.path.abspath(new_fp) != os.path.abspath(self.preset_path):
            i = 1
            while os.path.exists(os.path.join(d, "%s_%d.json" % (new_name, i))):
                i += 1
            new_fp = os.path.join(d, "%s_%d.json" % (new_name, i))
        try:
            data = load_preset_data(self.preset_path)
            data["name"] = os.path.splitext(os.path.basename(new_fp))[0]
            with open(new_fp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            if os.path.abspath(new_fp) != os.path.abspath(self.preset_path):
                os.remove(self.preset_path)
            self.report({"INFO"}, t("info_renamed", name=data["name"]))
        except Exception as e:
            self.report({"ERROR"}, t("err_rename_failed", err=e))
            return {"CANCELLED"}
        return {"FINISHED"}


class NODE_OT_EditNote(bpy.types.Operator):
    bl_idname = "node.edit_note"
    bl_label = "Edit Note"
    bl_options = {"REGISTER", "UNDO"}
    preset_path: bpy.props.StringProperty()
    note: bpy.props.StringProperty(name="Note", description="Preset note")

    def draw(self, context):
        self.layout.prop(self, "note", text=t("dlg_note"))

    def invoke(self, context, event):
        if self.preset_path and os.path.exists(self.preset_path):
            d = load_preset_data(self.preset_path)
            self.note = d.get("note", "")
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        if not self.preset_path or not os.path.exists(self.preset_path):
            self.report({"ERROR"}, t("err_file_missing"))
            return {"CANCELLED"}
        try:
            data = load_preset_data(self.preset_path)
            data["note"] = (self.note or "").strip()
            with open(self.preset_path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            self.report({"INFO"}, t("info_note_updated"))
        except Exception as e:
            self.report({"ERROR"}, t("err_note_failed", err=e))
            return {"CANCELLED"}
        return {"FINISHED"}


class NODE_OT_BackupPresets(bpy.types.Operator):
    bl_idname = "node.backup_presets"
    bl_label = "Backup Presets"
    bl_options = {"REGISTER"}

    def execute(self, context):
        d = get_presets_dir()
        files = [f for f in glob.glob(os.path.join(d, "*.json"))]
        if not files:
            self.report({"ERROR"}, t("err_no_backup"))
            return {"CANCELLED"}
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M")
        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        if not os.path.isdir(desktop):
            desktop = d
        out = os.path.join(desktop, "bd_node_preset_backup_%s.zip" % ts)
        try:
            with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
                for f in files:
                    z.write(f, os.path.basename(f))
        except Exception as e:
            self.report({"ERROR"}, t("err_backup_failed", err=e))
            return {"CANCELLED"}
        self.report({"INFO"}, t("info_backed_up", count=len(files), path=out))
        return {"FINISHED"}


class NODE_OT_RestorePresets(bpy.types.Operator):
    bl_idname = "node.restore_presets"
    bl_label = "Restore Presets"
    bl_options = {"REGISTER"}
    filepath: bpy.props.StringProperty(subtype="FILE_PATH", description="Select a backup zip file")

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        if not self.filepath or not os.path.exists(self.filepath):
            self.report({"ERROR"}, t("err_select_zip"))
            return {"CANCELLED"}
        d = get_presets_dir()
        try:
            with zipfile.ZipFile(self.filepath, "r") as z:
                z.extractall(d)
            cnt = len([n for n in os.listdir(d) if n.endswith(".json")])
        except Exception as e:
            self.report({"ERROR"}, t("err_restore_failed", err=e))
            return {"CANCELLED"}
        self.report({"INFO"}, t("info_restored", path=d, count=cnt))
        return {"FINISHED"}


# ----------------------------------------------------------------
# 面板
# ----------------------------------------------------------------
class NODE_PT_Palette(bpy.types.Panel):
    bl_space_type = "NODE_EDITOR"
    bl_region_type = "UI"
    bl_category = "Daniel"
    bl_label = "Node Preset 节点预设"

    def draw(self, context):
        layout = self.layout

        # ---- 语言切换（一键切换 中文 ⇄ English）----
        row_lang = layout.row(align=True)
        row_lang.label(text=t("lang_label"), icon="WORLD")
        row_lang.operator("node.npl_toggle_language", text=t("switch_to"), icon="URL")

        # ---- 保存区 ----
        box = layout.box()
        box.label(text=t("save_section"))
        col = box.column(align=True)
        col.prop(context.scene, "npl_preset_name", text=t("name"))
        col.prop(context.scene, "npl_preset_note", text=t("note"))
        box.operator("node.save_preset", text=t("save_btn"), icon="ADD")

        # ---- 预设列表 ----
        layout.separator()
        layout.label(text=t("saved_list"))
        d = get_presets_dir()
        files = sorted(glob.glob(os.path.join(d, "*.json")))
        if not files:
            layout.label(text=t("no_preset"), icon="INFO")
        for fp in files:
            name = os.path.splitext(os.path.basename(fp))[0]
            row = layout.row(align=True)
            row.operator("node.place_preset", text=name).preset_path = fp
            row.operator("node.rename_preset", text="", icon="GREASEPENCIL").preset_path = fp
            row.operator("node.edit_note", text="", icon="TEXT").preset_path = fp
            row.operator("node.delete_preset", text="", icon="TRASH").preset_path = fp
            note = load_preset_data(fp).get("note", "")
            if note:
                sub = layout.row()
                sub.label(text=t("note_prefix") + note, icon="DOT")

        # ---- 备份 / 恢复 ----
        layout.separator()
        box2 = layout.box()
        box2.label(text=t("backup_section"))
        row2 = box2.row(align=True)
        row2.operator("node.backup_presets", text=t("backup_btn"), icon="FILE_ARCHIVE")
        row2.operator("node.restore_presets", text=t("restore_btn"), icon="IMPORT")

        layout.separator()
        layout.label(text=t("storage_hint"), icon="FILE_FOLDER")

        # ---- 关于 / 使用说明 ----
        layout.separator()
        about = layout.box()
        about.label(text=t("about_title"), icon="INFO")
        about.label(text=t("maintainer"), icon="USER")
        for s in (t("step1"), t("step2"), t("step3"), t("step4")):
            about.label(text=s)


# ----------------------------------------------------------------
# 偏好设置：界面语言 + 预设保存路径
# ----------------------------------------------------------------
class NODE_PT_Preferences(bpy.types.AddonPreferences):
    bl_idname = __name__

    language: bpy.props.EnumProperty(
        name="UI Language",
        description="Language used in the panel",
        items=[
            ("zh", "中文", "Chinese"),
            ("en", "English", "English"),
        ],
        default="zh",
    )

    preset_path: bpy.props.StringProperty(
        name="Preset Path",
        description="Custom preset directory (leave empty to use the default extension user directory)",
        subtype="DIR_PATH",
        default="",
    )

    def draw(self, context):
        layout = self.layout
        # 偏好设置界面固定用「中英对照」展示，避免用户切了语言后看不懂设置项
        layout.label(text="界面语言 / UI Language")
        layout.prop(self, "language", text="")
        layout.separator()
        layout.label(text="预设保存路径 / Preset Path")
        layout.prop(self, "preset_path", text="")
        layout.label(text="留空 = 使用扩展默认用户目录（跨文件持久）；修改路径后，原有预设需手动复制到新路径")
        layout.label(text="Leave empty = default extension user directory (persists across files). "
                          "After changing the path, copy existing presets over manually")


# ----------------------------------------------------------------
# 注册
# ----------------------------------------------------------------
classes = (
    NODE_OT_ToggleLanguage,
    NODE_OT_SavePreset,
    NODE_OT_PlacePreset,
    NODE_OT_DeletePreset,
    NODE_OT_RenamePreset,
    NODE_OT_EditNote,
    NODE_OT_BackupPresets,
    NODE_OT_RestorePresets,
    NODE_PT_Palette,
    NODE_PT_Preferences,
)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.npl_preset_name = bpy.props.StringProperty(
        name="Preset Name", default="", description="Name used when saving a preset"
    )
    bpy.types.Scene.npl_preset_note = bpy.props.StringProperty(
        name="Preset Note", default="", description="Note attached when saving a preset"
    )


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
    if hasattr(bpy.types.Scene, "npl_preset_name"):
        del bpy.types.Scene.npl_preset_name
    if hasattr(bpy.types.Scene, "npl_preset_note"):
        del bpy.types.Scene.npl_preset_note


if __name__ == "__main__":
    register()
