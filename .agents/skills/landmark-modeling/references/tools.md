# 离线建模与校验工具（Landmark Modeling Tools）

本项目主体建模管线：`Art/Source/<category>/<asset_id>/asset.json -> source.generator / Tools/blender/<slug>_facade.py -> .blend -> .fbx`（`<category>` 为 `landmarks` / `structures` 等；`<district>` 为 `wulin` / `xihu` / `qianjiang` 等片区）。以下命令均在仓库根执行（Python 3.10+）。

---

## 1. 首层红线与路缘净距体检（必过硬门禁）

```powershell
uv run --with "shapely>=2.1" python -X utf8 Tools/city/check_asset_clearance.py Art/Source/<category>/<asset_id>/asset.json Data/City/build/<district>/local.json --ground-slice
```

- 检查器通过本机 Blender 5.3 的 FBX 读取器获得交付网格，在实例实际变换下检查低位几何和生成人行道、步道、自行车道、车行道的交集。边、面和零面积的直立墙片均参与检查。若旧版 `blockout.json` 缺少 `road_clearance`，先按仓库说明重跑 `build_blockout.py`。
- 返回码 0 表示通过，1 表示几何侵入，2 表示输入或生成数据有误。每栋报告位于 `Data/City/build/<district>/landmark_clearance/<asset_id>.json`，含违规见证点、源文件指纹及关卡探针。
- 桥梁用桥墩和梯段的低位实体核查道路占用，同时检查跨路部分的桥底净高。入口、固定玻璃与实际开放通道的世界查询由 LookDev 在摆放和材质重放后执行。

---

## 2. 独立 Blender 生成器与动态立面插件规范（零共享文件冲突）

- **片区建筑类（`source.generator` 为 `Tools/reference/hangzhou/blender/make_wulin_building.py` 等片区建筑生成器）**：支持**动态插件自动发现**——只需在 `Tools/blender/` 新建独立文件 **`<slug>_facade.py`**（如 `lm_hangzhou_grand_hotel` → `hangzhou_grand_hotel_facade.py`），并导出 `def build_<slug>(mesh, p, s):`（或整栋签名 `def build_asset(mesh, asset):`）；**严禁修改 `Tools/reference/hangzhou/blender/wulin_tower_facades.py` 等共享路由文件**，多栋并发执行离线建模零写冲突。
- **非片区建筑构筑物（桥梁、天桥、雕塑、古建亭台、异形文化场馆、地铁口等）**：直接编写独立生成器脚本并在 `asset.json` 的 `source.generator` 中登记，按该脚本执行重建。

重建与导出命令（将 `<generator>` 替换为 `asset.json` 中的 `source.generator`）：
```powershell
$Blender = "$env:ProgramFiles\Blender Foundation\Blender 5.3\blender.exe"
& $Blender --background --python <generator> -- --manifest Art/Source/<category>/<asset_id>/asset.json
& $Blender --background --python Tools/blender/export_asset.py -- --manifest Art/Source/<category>/<asset_id>/asset.json
```

---

## 3. 可选离线辅助脚本速查（直墙 OBJ / 投影残差 / 取色比对）

脚本位于 `.agents/skills/landmark-modeling/scripts/`，示例配置在 `assets/`：
- `build_facades.py assets/frontage.json --out-dir build`：按测量站点批量生成直墙开洞三角化 OBJ（Blender 导入前向 Y、上向 Z）。
- `check_sections.py assets/frontage-probes.json build/frontage.obj`：对导出的 OBJ 做门洞净空盒裁切与视线命中顺序校验。
- `check_projection.py assets/forecourt-view.json`：计算三维轮廓控制点在实拍原幅像素上的拟合与留出点重投影残差。
- `sample_materials.py assets/lobby-patches.json photo.jpg render.png`：对同构图裁切的渲染图与原片逐采样区输出 RGB 中位数差值（需 Pillow）。
