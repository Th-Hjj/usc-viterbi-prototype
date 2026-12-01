"""Photograph the close-range model views in the actual UE world; these are not photo matches."""
import sys,json
from pathlib import Path
from PIL import Image,ImageFont,ImageDraw
from editor import Client,call_editor,ROOT
from cameras import registry,OUT
HERE=Path(__file__).resolve().parent
def main():
    c=Client('http://127.0.0.1:8000/mcp',timeout=120);dest=OUT/'closeups'
    board=Image.new('RGB',(1494,1370),(242,240,233));d=ImageDraw.Draw(board);ft=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',24)
    d.text((33,25),'武林街区  /  Unreal 关卡近景',font=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',40),fill='#26342c')
    names={'office-interior':'杭州中心 · 门厅与接待台','atrium-descent':'东中庭 · 楼梯与下层商铺','tower-a-shop':'杭州大厦 A · 橱窗陈列','department-shop':'杭州百货 · 店窗与照明','parked-cycle':'杭州剧院前 · 单车及五金','guoda-inlay':'国大北前场 · 石铺嵌环'}
    try:
        c.initialize()
        for i,(id,label) in enumerate(names.items()):
            v=registry()['wulin.finish.'+id];nm=v['id']
            call_editor(c,f"import runpy\ns=runpy.run_path({(HERE/'cameras.py').as_posix()!r})['shoot']\nstr(await s(call_tool,{v!r},1.64102564,'closeups'))")
            q=json.loads((dest/(nm+'.json')).read_text(encoding='utf8'));im=Image.open(dest/(nm+'.png')).crop(q['crop']);im.save(dest/(nm+'_fit.png'))
            x=32+i%2*719;y=94+i//2*419
            im.thumbnail((704,360),Image.Resampling.LANCZOS);board.paste(im,(x+(704-im.width)//2,y+(360-im.height)//2));d.text((x,y+367),label,font=ft,fill='#26342c')
        board.save(OUT/'关卡近景.jpg',quality=93)
    finally:c.close()
if __name__=='__main__':main()
