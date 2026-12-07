"""Compress guest screenshots and create labelled contact sheets for inspection."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import json,zipfile,sys
if len(sys.argv)==3:
 source=Path(sys.argv[1]);out=Path(sys.argv[2])
else:
 if 'rdinit=/mc-init' not in Path('/proc/cmdline').read_text():raise RuntimeError('Supply source/output directories, or run in the guest')
 source=Path('/results/screenshots');out=Path('/results/visuals')
out.mkdir(parents=True,exist_ok=True)
font=ImageFont.truetype(str(Path(__file__).resolve().parents[2]/'shell/assets/fonts/DejaVuSans.ttf'),16)
files=sorted(source.glob('*.png'))
for path in files:
 Image.open(path).convert('RGB').save(out/path.name,optimize=True)
for page,start in enumerate(range(0,len(files),6),1):
 group=files[start:start+6];sheet=Image.new('RGB',(1280,3*430),'#242322');draw=ImageDraw.Draw(sheet)
 for i,path in enumerate(group):
  im=Image.open(path).convert('RGB');im.thumbnail((640,400));x=(i%2)*640;y=(i//2)*430
  draw.text((x+8,y+5),path.stem,fill='white',font=font);sheet.paste(im,(x+(640-im.width)//2,y+30))
 sheet.save(out/('contact-'+str(page).zfill(2)+'.jpg'),quality=90)
manifest=[{'file':p.name,'dimensions':list(Image.open(p).size)} for p in files]
(out/'manifest.json').write_text(json.dumps(manifest,indent=2))
with zipfile.ZipFile(out/'screenshots.zip','w',zipfile.ZIP_STORED) as archive:
 for p in out.glob('*.png'):archive.write(p,p.name)
 archive.write(out/'manifest.json','manifest.json')
print(json.dumps({'images':len(files),'contacts':(len(files)+5)//6,'archive_bytes':(out/'screenshots.zip').stat().st_size}))
