"""Regress the felt texture inside the erased ball areas (reads and rewrites the folders of table_plate.py)."""
import json
from pathlib import Path
import sys
import cv2
import numpy as np
from PIL import Image
from table_plate import fill_felt

source,out,config=map(Path,sys.argv[1:])
cfg=json.loads(config.read_text())
for case in sorted(p for p in source.iterdir() if (p/'metrics.json').exists()):
    target=out/case.name
    target.mkdir(parents=True,exist_ok=True)
    for k in ('source','raw_lama','hard_paste','mask','cloth_mask','cloth_overlay'):
        (target/(k+'.png')).write_bytes((case/(k+'.png')).read_bytes())
    rgb=np.asarray(Image.open(case/'source.png'))
    base=np.asarray(Image.open(case/'hard_paste.png'))
    body=np.asarray(Image.open(case/'mask.png'))>0
    cloth=np.asarray(Image.open(case/'cloth_mask.png'))>0
    plate,patches=fill_felt(rgb,base,body,cloth,cfg)
    assert np.array_equal(rgb[~body],plate[~body])
    Image.fromarray(plate).save(target/'plate.png')
    m=json.loads((case/'metrics.json').read_text())
    m['felt_components']=patches
    (target/'metrics.json').write_text(json.dumps(m,indent=2))
    print(case.name,flush=True)
