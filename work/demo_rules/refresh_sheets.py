from pathlib import Path
import cv2,numpy as np
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'work/demo_rules/clip_refresh'


def sheet(path,times,target,width=480):
    cap=cv2.VideoCapture(str(path));tiles=[]
    try:
        for t in times:
            cap.set(cv2.CAP_PROP_POS_MSEC,t*1000);ok,f=cap.read()
            if not ok:raise ValueError('Review frame missing')
            image=Image.fromarray(cv2.cvtColor(f,cv2.COLOR_BGR2RGB));image.thumbnail((width,270))
            tile=Image.new('RGB',(width,290),'black');tile.paste(image,(0,20))
            ImageDraw.Draw(tile).text((3,3),f'{path.stem} {t:.2f} s',fill='white');tiles.append(tile)
    finally:cap.release()
    canvas=Image.new('RGB',(width*4,290*((len(tiles)+3)//4)))
    for i,tile in enumerate(tiles):canvas.paste(tile,((i%4)*width,(i//4)*290))
    canvas.save(target,quality=90)


def main():
    for path,times in [
        ('data/external/mot20_street_pedestrians/raw/MOT20-04-raw.mp4',[5,11.0,11.6,36]),
        ('data/external/mot17_street_pedestrians/raw/MOT17-04-DPM-raw.mp4',[0,10,20,30]),
        ('data/external/mot20_outdoor/raw/MOT20-03-raw.mp4',[10,25.4,26,85.2])]:
        sheet(ROOT/path,times,OUT/(Path(path).stem+'-review.jpg'))
    path=OUT/'weapon_candidates/karachi_street_cctv.webm'
    if path.exists():sheet(path,np.linspace(0,98,32),OUT/'weapon_candidates/karachi-review.jpg',360)


if __name__=='__main__':main()
