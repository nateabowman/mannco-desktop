#!/usr/bin/env python3
"""Opt-in, local-only TF2 VPK extraction. No Valve assets are distributed."""
import argparse, json, os, re, struct, zlib, hashlib, io, tempfile, shutil, time
import importlib.metadata
import wave
from pathlib import Path
MANIFEST=Path(__file__).with_name('tf2-assets.json')
CURATED=json.loads(MANIFEST.read_text())
ALLOWLIST={x['source'] for x in CURATED if not x['source'].startswith('resource/')}
ALLOWLIST |= {x['material'] for x in CURATED if x.get('material')}
ALLOWLIST |= {x['mask'] for x in CURATED if x.get('mask')}

def discover():
    roots=[Path.home()/'.steam/steam',Path.home()/'.local/share/Steam']
    for root in roots[:]:
        file=root/'steamapps/libraryfolders.vdf'
        if file.exists():
            roots.extend(Path(p.replace('\\\\','\\')) for p in re.findall(r'"path"\s+"([^"]+)"',file.read_text()))
    return sorted({(root/'steamapps/common/Team Fortress 2/tf').resolve() for root in roots if (root/'steamapps/common/Team Fortress 2/tf').exists()})

def extract(vpk,destination,apply=False,collect=None):
    with vpk.open('rb') as f:
        signature,version,size=struct.unpack('<III',f.read(12))
        if signature!=0x55AA1234 or version not in (1,2):raise ValueError('Unsupported VPK')
        header=12 if version==1 else 28
        f.seek(header);tree=f.read(size);offset=0;written=[]
        def string():
            nonlocal offset
            end=tree.index(b'\0',offset);value=tree[offset:end].decode('utf8');offset=end+1;return value
        while True:
            extension=string()
            if not extension:break
            while True:
                directory=string()
                if not directory:break
                while True:
                    name=string()
                    if not name:break
                    crc,preload,archive,start,length,terminator=struct.unpack_from('<IHHIIH',tree,offset);offset+=18
                    if terminator!=0xffff:raise ValueError('Invalid VPK entry')
                    pre=tree[offset:offset+preload];offset+=preload
                    path=(('' if directory==' ' else directory+'/')+name+('.'+extension if extension!=' ' else '')).lower()
                    if path not in ALLOWLIST:continue
                    if length+preload>16*1024*1024:raise ValueError('Allowlisted asset exceeds size limit')
                    archive_path=vpk if archive==0x7fff else vpk.with_name(vpk.name.removesuffix('_dir.vpk')+'_'+str(archive).zfill(3)+'.vpk')
                    with archive_path.open('rb') as data:
                        data.seek(header+size+start if archive==0x7fff else start);raw=pre+data.read(length)
                    if len(raw)!=length+preload or zlib.crc32(raw)!=crc:raise ValueError('VPK checksum failed: '+path)
                    if collect is not None:
                        collect[path]=(raw,str(archive_path),crc)
                        written.append(path)
                        continue
                    target=destination/path
                    print(('EXTRACT ' if apply else 'WOULD EXTRACT ')+path)
                    if apply:
                        target.parent.mkdir(parents=True,exist_ok=True,mode=0o700);target.write_bytes(raw);target.chmod(0o600)
                    written.append(path)
        return written

def import_pack(tf,target):
    from PIL import Image, ImageChops
    from srctools.vtf import VTF
    if importlib.metadata.version('srctools') != '2.7.0':
        raise ValueError('Use pinned srctools 2.7.0 import environment')
    raw_assets={}
    for vpk in sorted(tf.glob('*_dir.vpk')):extract(vpk,target,collect=raw_assets)
    target.mkdir(parents=True,exist_ok=True,mode=0o700)
    stage=Path(tempfile.mkdtemp(prefix='.staging-',dir=target))
    records=[]
    try:
        for item in CURATED:
            source=item['source']; material=''
            if source.startswith('resource/'):
                file=tf/source
                if not file.exists():continue
                raw=file.read_bytes();archive=str(file);crc=zlib.crc32(raw)
            elif source in raw_assets:raw,archive,crc=raw_assets[source]
            else:continue
            transformations=[];dimensions=None
            output=stage/item['output'];output.parent.mkdir(parents=True,exist_ok=True)
            if source.endswith('.vtf'):
                with io.BytesIO(raw) as stream:image=VTF.read(stream).get().to_PIL().convert('RGBA')
                dimensions=list(image.size)
                if item.get('aspect'):
                    image=image.resize((round(image.height*item['aspect']),image.height),Image.Resampling.LANCZOS)
                    transformations.append({'display_aspect':item['aspect'],'method':'Lanczos'})
                if item.get('material') in raw_assets:
                    material=raw_assets[item['material']][0].decode(errors='replace')
                if item.get('mask'):
                    if item['mask'] not in raw_assets:raise ValueError('Missing scoreboard distance mask')
                    mask_raw=raw_assets[item['mask']][0]
                    with io.BytesIO(mask_raw) as stream:mask=VTF.read(stream).get().to_PIL().convert('RGBA')
                    image=image.resize((512,256),Image.Resampling.LANCZOS)
                    coverage=mask.getchannel('A').resize(image.size,Image.Resampling.LANCZOS).point(lambda a:max(0,min(255,round((a-102)*255/26))))
                    image.putalpha(ImageChops.multiply(image.getchannel('A'),coverage))
                    transformations.append({'composite':'gradient with scoreboard distance-field coverage','mask':item['mask'],'mask_sha256':hashlib.sha256(mask_raw).hexdigest(),'softedges':[0.4,0.5]})
                elif '$distancealpha' in material.lower():
                    # Source distance-field edge reconstructed as coverage, never a raw mask.
                    image.putalpha(image.getchannel('A').point(lambda a:max(0,min(255,(a-112)*8))))
                    transformations.append({'distance_alpha':'coverage threshold 112, width 32'})
                if item.get('tint'):
                    alpha=image.getchannel('A');image=Image.new('RGBA',image.size,item['tint']);image.putalpha(alpha)
                    transformations.append({'rgb_tint':item['tint'],'alpha':'preserved'})
                image.save(output)
                transformations.insert(0,{'conversion':'VTF frame 0 mip 0 to RGBA PNG','alpha':'preserved'})
            else:
                if source.endswith('.ttf'):
                    from PIL import ImageFont
                    ImageFont.truetype(io.BytesIO(raw),16)
                if source.endswith('.wav'):
                    with wave.open(io.BytesIO(raw),'rb') as sound:
                        if sound.getnframes() <= 0:raise ValueError('Empty audio asset')
                output.write_bytes(raw)
            records.append({**item,'archive':archive,'crc32':crc,'source_sha256':hashlib.sha256(raw).hexdigest(),
                            'sha256':hashlib.sha256(output.read_bytes()).hexdigest(),'source_dimensions':dimensions,
                            'dimensions':list(image.size) if dimensions else None,'transformations':transformations,
                            'material_sha256':hashlib.sha256(material.encode()).hexdigest() if material else None})
        if not records:raise ValueError('No curated assets found; previous pack retained')
        manifest=tf.parents[2]/'appmanifest_440.acf'
        build=re.search(r'"buildid"\s+"(\d+)"',manifest.read_text()) if manifest.exists() else None
        provenance={'version':1,'steam_build':build.group(1) if build else None,'source':str(tf),
                    'owner':'Valve Corporation; personal local use only','converter':{'srctools':importlib.metadata.version('srctools'),'Pillow':importlib.metadata.version('Pillow')},
                    'assets':records,'missing':[x['role'] for x in CURATED if x['role'] not in {r['role'] for r in records}]}
        (stage/'PROVENANCE.json').write_text(json.dumps(provenance,indent=2))
        pack=target/('pack-'+str(time.time_ns()));os.replace(stage,pack)
        link=target/'.current-new';link.unlink(missing_ok=True);link.symlink_to(pack.name,target_is_directory=True)
        os.replace(link,target/'current')
        print(json.dumps({'pack':str(pack),'assets':len(records),'missing':provenance['missing']}))
        return provenance
    finally:
        if stage.exists():shutil.rmtree(stage)

def main():
    p=argparse.ArgumentParser();p.add_argument('--tf',type=Path);p.add_argument('--apply',action='store_true');args=p.parse_args()
    found=discover();tf=args.tf or (found[0] if len(found)==1 else None)
    if tf is None:print(json.dumps({'discovered':[str(x) for x in found],'message':'Choose --tf /path/to/Team Fortress 2/tf'}));return
    target=Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))/'mannco/tf2-local'
    if args.apply:import_pack(tf.resolve(),target)
    else:
        print(json.dumps({'source':str(tf),'roles':[x['role'] for x in CURATED],'target':str(target)}))
if __name__=='__main__':main()
