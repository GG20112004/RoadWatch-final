from pathlib import Path
import cv2
from PIL import Image,ImageDraw,ImageOps
for name,times in [('RSU_3_with_fall.MOV',[34+i for i in range(12)]),('njit-stopped-road.mp4',[30+i*5 for i in range(12)]),('Burglary039_x264.mp4',[145+i*5 for i in range(12)])]:
 cap=cv2.VideoCapture('data/road_demo/sources/'+name);out=Image.new('RGB',(1440,900),'white');draw=ImageDraw.Draw(out)
 for i,t in enumerate(times):
  cap.set(0 if False else cv2.CAP_PROP_POS_MSEC,t*1000);ok,f=cap.read()
  if ok:
   im=ImageOps.contain(Image.fromarray(cv2.cvtColor(f,cv2.COLOR_BGR2RGB)),(480,270));x,y=i%3*480,i//3*225
   im.thumbnail((480,200));out.paste(im,(x,y));draw.text((x+3,y+202),str(t)+'s',fill='black')
 cap.release();out.save('work/road-source-probe/fine-'+name+'.jpg')
