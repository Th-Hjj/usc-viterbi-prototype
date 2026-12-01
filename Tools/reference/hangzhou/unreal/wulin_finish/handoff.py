"""Build the review index from the real captures and reopened-world audit, never Blender renderings."""
import json,hashlib,math,html
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from cameras import ROOT,OUT,REF
REPORT=ROOT/'Game/Saved/Setup/WulinFinish'
DOC=ROOT/'Data/City/raw/research/wulin_detail_ue'
def rd(p):return json.loads(p.read_text(encoding='utf8'))
def small(im,w,h):
    a=im.copy();a.thumbnail((w,h),Image.Resampling.LANCZOS);return a
def main():
    audit=rd(REPORT/'audit_closeout.json');assert not audit['failures'] and not audit['dirty'] and audit['pie_world_count']==0
    ft='C:/Windows/Fonts/msyh.ttc';font=ImageFont.truetype(ft,21);title=ImageFont.truetype(ft,39);sub=ImageFont.truetype(ft,17)
    filenames={'030 南办公门厅':'center.south-entrance','东中庭北梯口':'mall-walk.frame-240','下沉花园夜间平台':'garden.stair-lights','西北前场银像':'center.winter-silver-sculpture'}
    board=Image.new('RGB',(1480,1450),(245,243,237));d=ImageDraw.Draw(board)
    d.text((37,23),'武林街区  /  实拍与最终 Unreal 关卡',font=title,fill='#27332b');d.text((39,82),'左：登记原片     右：重开后的正式关卡，同一摄影参数',font=font,fill='#59615d')
    for i,(label,k) in enumerate(filenames.items()):
        nm='wulin.'+k;q=rd(OUT/'final'/(nm+'.json'));ref=REF/q['view']['reference']['file'];photos=[Image.open(ref).convert('RGB'),Image.open(OUT/'final'/(nm+'_fit.png')).convert('RGB')]
        y=140+i*320;d.text((38,y),f'0{i+1}  {label}',font=font,fill='#343833')
        for j,im in enumerate(photos):
            a=small(im,690,265);x=37+j*711
            d.rectangle((x,y+40,x+690,y+305),fill='#d9d9d3');board.paste(a,(x+(690-a.width)//2,y+40+(265-a.height)//2))
    board.save(OUT/'实拍与关卡总览.jpg',quality=92)
    manifest=[]
    for phase in ('baseline','first','final','rain_night'):
        for p in sorted((OUT/phase).glob('wulin.*.json')):
            q=rd(p);id=q['view']['id'];img=p.with_name(id+'_compare.jpg');raw=p.with_suffix('.png')
            if img.is_file() and raw.is_file():manifest.append(dict(phase=phase,id=id,file=img.name,source=q['view']['reference']['file'],actual=q['actual'],crop=q['crop'],hash=hashlib.sha256(raw.read_bytes()).hexdigest()))
    (REPORT/'captures.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
    stats={}
    points={'门内右侧暖墙':(533,533),'西门玻璃后':(320,535),'中柱':(450,395),'台身下折面':(530,564),'屋檐后高窗':(537,415),'门前石铺':(546,625)}
    for label,p in [('实拍',REF/'refs/wulin/hangzhoucenter_landscape_030_2024.jpg')]+[(s,OUT/s/'wulin.center.south-entrance_fit.png') for s in ('baseline','first','final')]:
        im=np.asarray(Image.open(p).convert('RGB').resize((960,720)))
        stats[label]={n:np.median(im[y-2:y+3,x-2:x+3],axis=(0,1)).astype(int).tolist() for n,(x,y) in points.items()}
    (REPORT/'030_pixel_check.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf8')
    masks={}
    for k,p in [('photo',REF/'refs/wulin/mall_walk-240s_202608.jpg')]+[(k,OUT/k/'wulin.mall-walk.frame-240_fit.png') for k in ('first','final')]:
        a=np.asarray(Image.open(p).convert('RGB').resize((1920,1080))).astype(int);R,G,B=a.transpose(2,0,1);yy,xx=np.mgrid[:1080,:1920]
        mask=(R>G*1.48+5)&(R>B*1.28+6)&(xx>250)&(xx<1120)&(yy>467)&(yy<625)&(R>68)
        y,x=np.where(mask);masks[k]=dict(area=len(x),x_percentiles_2_50_98=np.percentile(x,[2,50,98]).round().tolist(),y_percentiles_2_50_98=np.percentile(y,[2,50,98]).round().tolist())
    (REPORT/'240_canopy_check.json').write_text(json.dumps(masks,ensure_ascii=False,indent=2),encoding='utf8')
    results={}
    for ph in ('baseline','first','final','rain_night'):results[ph]=sum(x['phase']==ph for x in manifest)
    assert results['final']>=25 and results['rain_night']==3,results
    cards=[]
    for a in manifest:
        if a['phase']!='final':continue
        nm=a['id'];file=a['file'];pairpath='final/'+file
        links='　'.join(f'<a href="{phase}/{file}">{title}</a>' for phase,title in [('baseline','原关卡'),('first','首次导入'),('final','最终同机位'),('rain_night','同角度雨夜')] if (OUT/phase/file).is_file())
        cards.append(f'<article><h3>{html.escape(nm.removeprefix("wulin."))}</h3><a href="{pairpath}"><img loading="lazy" src="{pairpath}" alt="左侧为实拍原片，右侧为 Unreal 关卡"></a><small>{html.escape(a["source"])}</small><p>{links}</p></article>')
    gallery="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>武林街区 · Unreal 实拍复核</title><style>*{box-sizing:border-box}body{max-width:1600px;margin:0 auto;background:#f3f1e9;color:#27352e;font:17px/1.5 system-ui;padding:3vw}h1{font-size:clamp(26px,3.5vw,52px);margin:12px 0}.sub,small{color:#59635b}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,540px),1fr));gap:22px}article{background:#fff;padding:15px}h3{font-size:18px;margin:0 0 11px}img{width:100%;display:block}a{color:#31594d}p{margin:8px 0}header{padding-bottom:20px}</style>
<header><small>HANGZHOU / WULIN</small><h1>实拍与 Unreal 关卡</h1><p class="sub">左实拍，右关卡。点图看原尺寸；有多轮复拍的机位，可以切换原关卡、首次导入和成品。雨夜为同角度材质检查。</p></header><main class="grid">"""+''.join(cards)+'</main></html>'
    (OUT/'所有实拍对照.html').write_text(gallery,encoding='utf8')
    def fmt(a):return '/'.join(str(i) for i in a)
    table='\n'.join(f"| {n} ({x},{y}) | "+' | '.join(fmt(stats[k][n]) for k in ('实拍','first','final'))+' |' for n,(x,y) in points.items())
    rides=ROOT/'Game/Saved/Setup/wulin-pie-rides.json'
    ride=rd(rides) if rides.is_file() else {}
    ride_table='\n'.join(f"| {n} | {v['outcome']} | {v['progress_m']:.1f} / {v['length_m']:.1f} | {v['max_path_offset_m']:.2f} |" for n,v in ride.items()) or '| — | 未运行 | — | — |'
    DOC.mkdir(parents=True,exist_ok=True);dest=DOC/'Unreal摆放与收尾.md'
    content=f"""# 武林非植被细部 · Unreal 摆放与收尾

**正式关卡** `{audit['map']}`，UE 5.9 Preview 2。已保存并重开检查；结束时 `{audit['weather']}`，PIE 世界 {audit['pie_world_count']} 个、脏包 {len(audit['dirty'])} 个。

[实拍／UE 总览](../../../../../Game/Saved/Views/wulin_finish/实拍与关卡总览.jpg) · [逐张浏览](../../../../../Game/Saved/Views/wulin_finish/所有实拍对照.html) · [逐张机位、原片和截图哈希](../../../../../Game/Saved/Setup/WulinFinish/captures.json) · [重开后的实际组件、碰撞与实例验收](../../../../../Game/Saved/Setup/WulinFinish/audit_closeout.json)

## 摆放与替换

- 根据项目 ENU 基准与 Blender 资产局部坐标导入 {audit['mesh_groups']} 组，保留既有 field、实体标记与地理原点。50类、481个既有非植被实例逐个核对绝对变换；46盏局部灯，实际组件 {audit['actual_component_slots']} 个槽逐个核实绑定。额外保留既有 {audit['retained_other_fields'][0]} 个实例组（{audit['retained_other_fields'][1]} 个实例）的网格和变换。
- 替换15处地下口对应的地面、入口原代理及下层构件。20公里远景平面改成680米片区以外的环面，内侧不挡光也不覆盖地下碰撞。两座桥四个接点的踏面及48条净空射线通过。6根信号杆、3个柱脚以及2盏环北灯的地面承托逐点核实。
- 喷泉由同一材质读天气集合与时间，在演出时切换青蓝、金、紫水色和水高；弧屏各用独立彩色贴图、日间/暮色/雨夜亮度。常态展馆玻璃与节展投影通过独立参数切换。Blender 展示时帧数不是工程节目时码。

## 同摄影点复查

初始基线 {results['baseline']} 张、首轮 {results['first']} 张、最终实拍机位 {results['final']} 张；另有 {results['rain_night']} 张同构图雨夜材质检查（不是独立雨夜原片）。拍摄使用当前 UE 编辑器 viewport，按实际输出视场、原始纵横比、滚转和主点裁切。

- **杭州中心 030**：新增双门两翼高窗、裙房压边与同色系硬铺；按实拍控制点提高局部墙面、天花和柱的日间亮度。保持了接待台位置。中间视廊内能分出暖墙、旋转门和台身，而不是一张背板。门楣与台身的虚实、上层裙房和日照阴影仍有差异。
- **东中庭**：从北梯顶 240 秒原帧反投红棚边线，并用独立2025航片校正两棚错位及约16°斜向；192秒侧面另拍。井底、红棚、扶手、四跑主梯和柱廊均在自己的高度。实拍的部分招牌、人群与临时招商不作固定陈列。
- **017 银像**：用既有坐石、树脚、盔顶和正射接地点重解长焦，保留雕塑原地理锚点；远处坐石与另一树脚不参与拟合。两季树冠及剪裁差异保留。不是第二次测得雕塑的绝对位置。
- **两块大屏**：发现国大导入的彩色画面被自动当作法线，导致共用采样的百货屏呈蓝紫。改回彩色压缩、sRGB 并重编译，晴天和雨夜同镜复查。屏内替代图案为原创无品牌内容。
- **国大北侧实体**：首轮 Interchange 建出了有8个材质槽却没有任何 LOD0 绘制分段的空壳。根因是北缘剖切留下无有效三角形的边；显式三角化、过滤退化面并重建，现逐件检查35组的非空渲染分段和模型尺寸。国大分段={audit['built_world_geometry']['lm_guoda_city_plaza']['render_sections']}，尺寸={audit['built_world_geometry']['lm_guoda_city_plaza']['size_m']}米。
- **花园与街具**：日夜两个独立花园视点；3条平台视线及4个保留园道点另有世界几何记录。两种短护栏、剧院黄单车均保留单视角实拍限制。仿真渲染不充当第二实拍。
- **夜间曝光**：从晴天切换的第一张夜景出现残留日照。最终首帧在原机位刷新实时天光与Lumen，并等候48次实际视口采样；所有采样临时设置均恢复。喷泉水面与人物上照分开，暖金与紫色节目另行定相拍摄。

030 原图大小960×720；同位置5×5像素中位RGB。正、反射面不直接等同于材料色。

| 区域 | 实拍 | 首轮 UE | 最终 UE |
|---|---|---|---|
{table}

## 运行中的电动车

| 登记路线 | PIE 实际结果 | 行驶进度／总长（米） | 距路线最大偏差（米） |
|---|---|---:|---:|
{ride_table}

## 复跑

1. 源是 `Art/Source/blockout/wulin_detail_review/wulin_detail_review.blend`；以后台 Blender 运行 `Tools/blender/export_wulin_finish.py`，生成米制 FBX、原生发光面贴图及 `Data/City/overrides/wulin/detail_finish.json`。针对复拍的局部修订在 `Tools/blender/wulin_finish/ue_photo_geometry.py`。摄影控制另见同目录 `finish_photo_controls.json`。
2. 在可见项目编辑器打开本关、停止PIE。用 `python -X utf8 Tools/unreal/wulin_finish/editor.py install COMMAND` 依次执行 `snapshot`、`import`、`materials`、`festival`、`place`、`reopen`、`validate reopened`。保存的最终网格和材质在 `/Game/HZD/Assets/blockout/wulin_detail_review` 与 `/Game/HZD/Materials/WulinDetail`。重新运行旧的全区基础生成器后，要再运行本收尾层 `place`。
3. 用 `Tools/unreal/wulin_finish/review.py` 分天气重拍，并恢复晴天下午。`handoff.py` 根据真实结果重建本索引。没有提交或推送。

**尚未现场核定**：两处车库的纵断、部分梯井与首跑深度、百大桥西伸段的现场净高、三件街具的独立第二方位，以及少数建筑绝对边界/历史轮廓。风险记录沿用前两阶段交回，没有当作测量验收通过。
"""
    dest.write_text(content,encoding='utf8');print(dest,results)
if __name__=='__main__':main()
