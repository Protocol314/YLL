from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from ultralytics import YOLO

from yll.synthetic_scene import SyntheticSceneSpec, render_scene


def iou(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    overlap = max(0.0, x2-x1)*max(0.0, y2-y1)
    return overlap/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-overlap)


def predict(model, rgb, box, confidence):
    result = model.predict(source=np.ascontiguousarray(rgb[:, :, ::-1]), imgsz=640,
                           conf=confidence, iou=0.7, max_det=300, augment=False,
                           rect=False, device='cpu', verbose=False)[0]
    pred = [{"class": result.names[int(c)], "score": float(s),
             "box": [float(x) for x in b], "iou": iou(b, box)}
            for b,s,c in zip(result.boxes.xyxy.tolist(), result.boxes.conf.tolist(),
                             result.boxes.cls.tolist(), strict=True)]
    matched = [p for p in pred if p['iou'] >= 0.5]
    return {"n": len(pred), "best_matched": max(matched, key=lambda x:x['score'], default=None),
            "max_iou": max((p['iou'] for p in pred), default=None),
            "top_score": max((p['score'] for p in pred), default=None), "predictions": pred}


def mark(rgb, box):
    """Add simulated printed marks inside bbox only; independent GT is unchanged."""
    im = Image.fromarray(rgb)
    draw = ImageDraw.Draw(im)
    x1,y1,x2,y2=box
    margin_x=(x2-x1)*0.12
    margin_y=(y2-y1)*0.12
    rect=(x1+margin_x,y1+margin_y,x2-margin_x,y2-margin_y)
    draw.rectangle(rect, outline=(40,40,40), width=3)
    draw.line((x1+margin_x,(y1+y2)/2,x2-margin_x,(y1+y2)/2), fill=(45,45,45), width=3)
    return np.array(im)


def main():
    base=Path('results/summaries/yolo_synthetic/20261127_cpu_v1/scenes.jsonl')
    rows=[json.loads(line) for line in base.read_text(encoding='utf-8').splitlines()]
    selected=[r for r in rows if r['split']=='train' and r['audit']['gt_missed_ids']]
    model_path=Path('weights/colab_yolo26n/best.pt')
    model=YOLO(str(model_path))
    records=[]
    def scene_spec(row):
        data = dict(row['spec'])
        for name in ('object_rgb','wall_rgb','floor_rgb'):
            data[name] = tuple(data[name])
        return SyntheticSceneSpec(**data)

    for row in selected:
        scene=render_scene(scene_spec(row))
        digest=hashlib.sha256(scene.image_rgb.tobytes()).hexdigest()
        if digest != row['image_rgb_bytes_sha256']:
            raise RuntimeError('renderer output differs from saved scene')
        if not records:
            Image.fromarray(scene.image_rgb).save('results/diagnostics/miss_v1/train_original.png')
            Image.fromarray(mark(scene.image_rgb,scene.truth.bbox_xyxy_px)).save(
                'results/diagnostics/miss_v1/train_marked.png')
        orig=predict(model,scene.image_rgb,scene.truth.bbox_xyxy_px,0.001)
        normal=predict(model,scene.image_rgb,scene.truth.bbox_xyxy_px,0.20)
        texture=predict(model,mark(scene.image_rgb,scene.truth.bbox_xyxy_px),scene.truth.bbox_xyxy_px,0.20)
        records.append({'scene_id':row['spec']['scene_id'], 'split':'train',
                        'ground_truth_box':scene.truth.bbox_xyxy_px,
                        'rgb_sha256':digest, 'low_confidence_0_001':orig,
                        'original_0_20':normal, 'printed_marks_0_20':texture})
    # Diagnostic height sweep on one *training* object. This is not a validation/test score.
    example=scene_spec(selected[0])
    heights=[]
    for z in [0.2,0.3,0.4,0.5,0.6,0.7,0.8]:
        scene=render_scene(replace(example,object_max_z_m=z))
        result=predict(model,scene.image_rgb,scene.truth.bbox_xyxy_px,0.20)
        heights.append({'max_z_m':z, 'gt_box':scene.truth.bbox_xyxy_px, 'result':result})
    result={'purpose':'training-split exploratory diagnostic; not a blind test',
            'model_sha256':hashlib.sha256(model_path.read_bytes()).hexdigest(),
            'cases':records,'height_sweep_one_training_scene':heights}
    out=Path('results/diagnostics/miss_v1/result.json')
    with out.open('x',encoding='utf-8') as stream:
        json.dump(result,stream,ensure_ascii=False,indent=2,allow_nan=False)
    print('cases',len(records))
    for r in records:
        print(r['scene_id'], 'low',r['low_confidence_0_001']['best_matched'],
              'normal_n',r['original_0_20']['n'],
              'marked',r['printed_marks_0_20']['best_matched'])
    for h in heights:
        match=h['result']['best_matched']
        print('height',h['max_z_m'],'n',h['result']['n'], 'best',match)

if __name__=='__main__':
    main()
