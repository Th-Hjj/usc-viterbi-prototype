# 杭州武林项目的参考脚本（只读）

这些文件从 `E:\HangzhouDelivery` 原样复制，2026-11-30，提交 `560e327`。它们是例子，不是本项目的工具：

- **不能直接运行。** 它们引用的是杭州的模块名（`wulin_mesh`、`wulin_facade` 等）、内容路径（`/Game/HZD/`）和数据（`Data/City/normalized/wulin/`），这些在本仓库里都改了名或不存在。
- **不要修改。** 要用其中的做法，在 `Tools/` 下新写，名字和路径按本项目的约定。
- 本项目的检查脚本不扫描这个目录。

## 找什么看哪里

| 想做的事 | 看这个 |
| --- | --- |
| 写一栋楼的立面模块（现行标准） | `blender/zhejiang_grand_hotel_facade.py`、`blender/make_zhejiang_grand_hotel_atlas.py` |
| 立面网格的用法（竖肋、楼层带、亮窗共用一张网格） | `blender/zhejiang_grand_hotel_facade.py` 里的塔楼部分；库在 `Tools/blender/facade_grid.py` |
| 柱廊式的公共建筑 | `blender/wulin_exhibition_hall.py` |
| 喷泉的几何和水景材质 | `blender/make_wulin_fountain.py`、`unreal/setup_wulin_fountain_lookdev.py` |
| 广场的花坛、草坪、种植、座椅 | `blender/make_plaza_beds.py`、`make_plaza_turf.py`、`make_plaza_planting.py`、`make_plaza_blossom.py`、`make_plaza_furniture.py`、`make_wulin_forecourt.py` |
| 树的建模 | `blender/make_wulin_avenue_tree.py`、`make_wulin_mall_multistem.py`、`make_wulin_low_planting.py` |
| 灯具和小设施 | `blender/make_wulin_road_lamp.py`、`make_wulin_street_objects.py` |
| 一栋楼在 Unreal 里的材质和灯光重放脚本 | `unreal/setup_zhejiang_grand_hotel_lookdev.py` |
| 招牌和文字的材质 | `unreal/build_zhejiang_grand_hotel_sign_material.py` |
| 照片对位、机位求解、成组审图 | `unreal/wulin_finish/photo_fit.py`、`cameras.py`、`review.py`、`gallery.py` |
| 带断言的验证脚本怎么写 | `unreal/verify_wth03_celestial.py`、`unreal/check_ride_surface.py` |
| 雨、积水、水花（本项目暂不用） | `unreal/setup_rain_fx.py`、`setup_puddle_splash.py`、`blender/make_rain_meshes.py`、`city/build_puddle_hydro.py` |

早期的几栋楼（`guoda_ground.py`、`theatre_facade.py`、`hanglung_facade.py`、`hangzhou_center_facade.py`、`wulin_tower_facades.py`）早于现行标准，后来被判定要返工，看它们时留意 `Docs/reference/hangzhou/wulin-lessons.md` 里记的问题。
