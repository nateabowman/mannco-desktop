#!/usr/bin/env python3
"""Pre-render neutral boot art from the local, verified pack. Never distribute it."""
import argparse,json,shutil
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps
p=argparse.ArgumentParser();p.add_argument('assets',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
a.output.mkdir(parents=True,exist_ok=True)
pack=json.loads((a.assets/'PROVENANCE.json').read_text());roles={x['role']:a.assets/x['output'] for x in pack['assets']}
logo=Image.open(roles['mannco']).convert('RGBA')
canvas=Image.new('RGBA',(2560,1440),'#242321');art=ImageOps.contain(logo,(900,450));canvas.alpha_composite(art,((canvas.width-art.width)//2,430))
d=ImageDraw.Draw(canvas);font=ImageFont.truetype(str(roles['secondary']),42);d.text((1280,940),'EMPLOYEE STARTUP',font=font,fill='#f1e6ce',anchor='mm')
canvas.convert('RGB').save(a.output/'mannco.png')
folder=a.output/'plymouth';shutil.copytree(Path(__file__).parent/'plymouth/mannco',folder,dirs_exist_ok=True)
logo.save(folder/'logo.png')
Image.new('RGBA',(320,12),'#3b3935').save(folder/'track.png');Image.new('RGBA',(320,12),'#bda378').save(folder/'fill.png');Image.new('RGBA',(8,8),'#f1e6ce').save(folder/'bullet.png')
