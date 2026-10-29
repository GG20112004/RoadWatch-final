"""Bounded licensed-source candidate download, no models or test scoring."""
from pathlib import Path
from datetime import datetime,timezone
import urllib.request,json,hashlib
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'work/demo_rules/clip_refresh/weapon_candidates';OUT.mkdir(parents=True,exist_ok=True)
PAGE="https://commons.wikimedia.org/wiki/File:CCTV_footage_of_residents_at_a_local_eatery_in_Karachi%27s_Gulshan-e-Iqbal_being_robbed_in_plain_sight.webm"
URL="https://upload.wikimedia.org/wikipedia/commons/0/02/CCTV_footage_of_residents_at_a_local_eatery_in_Karachi%27s_Gulshan-e-Iqbal_being_robbed_in_plain_sight.webm"


def get(url,path,limit):
    if path.exists():return path.read_bytes()
    request=urllib.request.Request(url,headers={'User-Agent':'RoadWatch academic demo source review/1.0'})
    with urllib.request.urlopen(request,timeout=60) as response:
        b=response.read(limit+1)
        if len(b)>limit:raise ValueError('Candidate exceeds download bound')
    path.write_bytes(b);return b


def main():
    html=get(PAGE,OUT/'SOURCE_LICENSE.html',1024**2)
    if b'public domain' not in html.lower():raise ValueError('Licence declaration absent')
    payload=get(URL,OUT/'karachi_street_cctv.webm',32*1024**2)
    row=dict(source_page=PAGE,media_url=URL,downloaded_utc=datetime.now(timezone.utc).isoformat(),
             path=(OUT/'karachi_street_cctv.webm').relative_to(ROOT).as_posix(),bytes=len(payload),sha256=hashlib.sha256(payload).hexdigest(),
             source_license_sha256=hashlib.sha256(html).hexdigest(),
             license='Wikimedia Commons declares public domain (automated CCTV/no original authorship); source Reddit repost, uploader CCTV. Not a CC grant by the camera owner. Jurisdiction/underlying provenance not independently certified.',
             disposition='Review candidate only; require visible handgun/street scene and dedup. No inference, labels, training or frozen-test scoring.')
    (OUT/'receipt.json').write_text(json.dumps(row,indent=2));print(json.dumps(row,indent=2))


if __name__=='__main__':main()
