import os,json,subprocess,datetime,math,time
import requests
import numpy as np
import soundfile as sf
from kokoro import KPipeline
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
P=Path('output');P.mkdir(exist_ok=True)
def cmd(*a): subprocess.run(a,check=True)
def api(url,**kw):
 r=requests.post(url,data=kw,timeout=60);r.raise_for_status();return r.json()
# Curated, source-linked stories; no fabricated dialogue or graphic reconstruction.
cases=json.loads(Path('cases.json').read_text()); state=Path('state.json'); done=json.loads(state.read_text()) if state.exists() else []
case=next((c for c in cases if c['id'] not in done),None)
if not case: raise SystemExit('No unused verified stories. Add more cases before publishing.')
font='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'; bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
def wrap(d,s,f,w):
 lines=[''];
 for word in s.split():
  trial=(lines[-1]+' '+word).strip()
  if d.textlength(trial,font=f)>w and lines[-1]:lines.append(word)
  else:lines[-1]=trial
 return lines
pipeline=KPipeline(lang_code='a')
chunks=[audio for _,_,audio in pipeline(' '.join(case['scenes']), voice='am_michael', speed=1.0) if audio is not None]
if not chunks: raise RuntimeError('No narration generated')
sf.write(str(P/'narration.wav'),np.concatenate(chunks),24000)
duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(P/'narration.wav')]))
# Fit narration to the full minute, preserving pitch.
ratio=duration/59.0
filters=[]
while ratio<0.5: filters.append('atempo=0.5'); ratio/=0.5
while ratio>2: filters.append('atempo=2'); ratio/=2
filters.append(f'atempo={ratio}'); filters.append('apad')
cmd('ffmpeg','-y','-loglevel','error','-i',str(P/'narration.wav'),'-af',','.join(filters),'-t','60',str(P/'voice.wav'))
for i,s in enumerate(case['scenes']):
 im=Image.new('RGB',(1080,1920),'#142238');d=ImageDraw.Draw(im)
 d.rectangle((0,0,1080,280),fill='#0b1525');d.text((70,80),'CRIMETOON / CASE FILE',font=ImageFont.truetype(bold,43),fill='#f4c76b')
 d.text((70,165),f'EPISODE {case["id"]}  •  {i+1}/6',font=ImageFont.truetype(font,36),fill='white')
 # Original cartoon narrator, abstract city background, no perpetrator likeness.
 for j in range(7):
  x=j*165;h=200+(j*97+i*71)%330;d.rectangle((x,1050-h,x+135,1050),fill='#263b52')
  for y in range(1080-h,1020,75):d.rectangle((x+25,y,x+48,y+30),fill='#d4a85d')
 d.ellipse((335,420,745,830),fill='#e3b18b',outline='#0b1525',width=12);d.polygon([(270,535),(810,535),(690,390),(390,390)],fill='#334e68');d.rectangle((285,520,795,555),fill='#0b1525');d.ellipse((425,610,465,650),fill='#142238');d.ellipse((615,610,655,650),fill='#142238');d.arc((475,665,605,745),0,180,fill='#142238',width=8);d.rounded_rectangle((250,805,830,1150),radius=100,fill='#52738a');d.polygon([(440,805),(540,980),(640,805)],fill='#f1e4d3')
 d.rounded_rectangle((55,1200,1025,1740),radius=35,fill='#0b1525');f=ImageFont.truetype(bold,55)
 for k,line in enumerate(wrap(d,s,f,870)):d.text((100,1260+k*72),line,font=f,fill='white')
 d.text((70,1800),'Documented history • Illustrated narration',font=ImageFont.truetype(font,32),fill='#f4c76b');im.save(P/f'{i}.png')
 cmd('ffmpeg','-y','-loglevel','error','-loop','1','-i',str(P/f'{i}.png'),'-vf',"zoompan=z='1.01+0.00015*on':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=1080x1920:fps=24",'-t','10','-c:v','libx264','-preset','fast','-pix_fmt','yuv420p',str(P/f'{i}.mp4'))
(P/'concat.txt').write_text('\n'.join(f"file '{i}.mp4'" for i in range(6)))
cmd('ffmpeg','-y','-loglevel','error','-f','concat','-safe','0','-i',str(P/'concat.txt'),'-i',str(P/'voice.wav'),'-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-t','60','-movflags','+faststart',str(P/'reel.mp4'))
if os.getenv('PUBLISH')!='true': raise SystemExit(0)
# Public video hosting via a GitHub release, requiring a public repository.
tag='episode-'+case['id']; repo=os.environ['GITHUB_REPOSITORY'];cmd('gh','release','create',tag,str(P/'reel.mp4'),'--title',tag)
url=f'https://github.com/{repo}/releases/download/{tag}/reel.mp4'
base='https://graph.instagram.com/'+os.environ['IG_API_VERSION']+'/'+os.environ['IG_USER_ID'];token=os.environ['IG_TOKEN']
caption=case['title']+'\nSource: '+case['source']+'\nIllustrated documentary. #TrueCrime #CrimeHistory #Animation'
media=api(base+'/media',media_type='REELS',video_url=url,caption=caption,access_token=token)['id']
for _ in range(60):
 r=requests.get('https://graph.instagram.com/'+os.environ['IG_API_VERSION']+'/'+media,params={'fields':'status_code','access_token':token},timeout=30);r.raise_for_status();status=r.json()['status_code']
 if status=='FINISHED':break
 if status in ('ERROR','EXPIRED'):raise RuntimeError(status)
 time.sleep(15)
else:raise RuntimeError('Media processing timed out')
print(api(base+'/media_publish',creation_id=media,access_token=token));done.append(case['id']);state.write_text(json.dumps(done))
