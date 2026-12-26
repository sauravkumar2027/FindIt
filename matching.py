"""Visual retrieval and corpus-wide TF-IDF. No network calls."""
from pathlib import Path
from collections import Counter
import io, math, re
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps

opts = ort.SessionOptions()
opts.intra_op_num_threads = 1
opts.inter_op_num_threads = 1
# Return temporary tensors between the three models on a 512 MiB CPU host.
opts.enable_cpu_mem_arena = False
opts.enable_mem_pattern = False
opts.add_session_config_entry("session.intra_op.allow_spinning","0")
model = ort.InferenceSession(str(Path(__file__).with_name('features.onnx')), opts,
                             providers=['CPUExecutionProvider'])
dino = ort.InferenceSession(str(Path(__file__).with_name('dino.onnx')), opts,
                            providers=['CPUExecutionProvider'])
segmenter = ort.InferenceSession(str(Path(__file__).with_name('u2netp.onnx')), opts,
                                 providers=['CPUExecutionProvider'])
WIDTH = 1280 + 384
VECTOR_BYTES = 4 * WIDTH * 4

def unit(x):
    return x / max(np.linalg.norm(x), 1e-8)

def tensor(im):
    x = np.asarray(im,dtype=np.float32)/255
    x = (x - np.float32([.485,.456,.406])) / np.float32([.229,.224,.225])
    return x.transpose(2,0,1)[None]

def trim_clutter(solid,alpha):
    """Trim thin intrusions only when a single bulky center dominates the mask."""
    from PIL import ImageFilter
    binary = Image.fromarray(solid.astype('uint8')*255)
    x,y,r,b = binary.getbbox()
    radius = int(min(r-x,b-y)*.16)
    if radius<4:
        return alpha
    # Morphological opening at half resolution limits work on the CPU.
    small = np.asarray(binary.resize((160,160),Image.Resampling.NEAREST))>0
    size = 2*(radius//2)+1
    for reduce in (np.all,np.any):
        for axis in (0,1):
            padding = [(0,0),(0,0)]
            padding[axis] = (size//2,size//2)
            runs = np.lib.stride_tricks.sliding_window_view(
                np.pad(small,padding,mode='edge'),size,axis=axis)
            small = reduce(runs,axis=-1)
    opened = Image.fromarray(small.astype('uint8')*255)
    core = np.asarray(opened.resize((320,320),Image.Resampling.NEAREST))>0
    if not .68 < core.sum()/solid.sum() < .97:
        return alpha
    x1,y1,x2,y2 = opened.getbbox()
    # Keep straps, handles and gaps unless a large, compact central body remains.
    if core.sum() < .62*4*(x2-x1)*(y2-y1):
        return alpha
    if not ((2*x1-x>.10*(r-x) and r-2*x2>.10*(r-x)) or
            (2*y1-y>.10*(b-y) and b-2*y2>.10*(b-y))):
        return alpha
    boundary = opened.resize((320,320)).filter(ImageFilter.GaussianBlur(1))
    return alpha*(np.asarray(boundary,dtype=np.float32)/255)

def foreground(jpeg):
    """Crop around the salient object and replace clutter with neutral gray."""
    with Image.open(io.BytesIO(jpeg)) as src:
        im = src.convert('RGB')
    x = tensor(im.resize((160,160),Image.Resampling.LANCZOS))
    prob = segmenter.run([segmenter.get_outputs()[0].name],
                         {segmenter.get_inputs()[0].name:x})[0][0,0]
    prob = np.asarray(Image.fromarray(prob.astype(np.float32)).resize((320,320),Image.Resampling.BILINEAR))
    solid = prob >= .5
    if not .005 < solid.mean() < .97 or prob.max() < .7:
        return im,False
    # Use a soft boundary to retain fine edges, but exclude faint background.
    alpha = trim_clutter(solid,np.clip((prob-.15)/.7,0,1))
    mask = Image.fromarray((255*alpha).astype('uint8')).resize(im.size,Image.Resampling.BILINEAR)
    box = mask.point(lambda n: 255 if n>=96 else 0).getbbox()
    if not box:
        return im,False
    left,top,right,bottom = box
    side = int(max(right-left,bottom-top)*1.16)
    if side<16:
        return im,False
    canvas = Image.new('RGB',(side,side),(230,230,230))
    canvas.paste(im,((side-left-right)//2,(side-top-bottom)//2),mask)
    return canvas,True

def embedding(jpeg):
    """Store four separate descriptors to allow orientation alignment at retrieval."""
    im,_ = foreground(jpeg)
    crops = [im.resize((224,224)),ImageOps.fit(im,(224,224)),
             ImageOps.fit(im,(224,224),bleed=.12)]
    vectors = []
    for angle in (0,90,180,270):
        views = [tensor(crop.rotate(angle)) for crop in crops]
        mobile = model.run(None,{model.get_inputs()[0].name:views[0]})[0].flatten()
        features = [unit(dino.run(None,{'pixel_values':x})[0][0,0]) for x in views]
        # A 2:1 norm ratio gives DINO 80% of the dot product.
        vectors.append(unit(np.concatenate((unit(mobile),2*unit(np.mean(features,axis=0))))))
    return np.asarray(vectors,np.float32).tobytes()

def visual_score(left,right):
    """Try each relative quarter-turn. Require agreement across all four orientations."""
    a,b = (np.frombuffer(v,np.float32).reshape(-1,WIDTH) for v in (left,right))
    pairs = (a @ b.T).reshape(len(a)//4,4,len(b)//4,4)
    aligned = [np.roll(pairs,shift,axis=3).diagonal(axis1=1,axis2=3).mean(-1)
               for shift in range(4)]
    return float(np.clip(np.max(aligned),0,1))

def photo(data):
    """Normalize orientation, discard metadata and return JPEG + unit embedding."""
    with Image.open(io.BytesIO(data), formats=['JPEG','PNG','WEBP']) as src:
        if src.width * src.height > 2000000:
            raise ValueError('Resize before submitting')
        im = ImageOps.exif_transpose(src).convert('RGB')
    im.thumbnail((900,900))
    buf = io.BytesIO()
    im.save(buf,'JPEG',quality=87)
    jpeg = buf.getvalue()
    return jpeg, embedding(jpeg)

def tokens(row):
    desc = row['description'].casefold().strip(' .!?-')
    # Only skip a whole placeholder. Keep meaningful phrases such as "no case".
    if re.fullmatch(r'no+|none|n/?a|nil|nothing|no description|not applicable',desc):
        desc = ''
    words = re.findall(r'\w+', row['title'].casefold()+' '+desc)
    return Counter(w for w in words if w not in 'the it a at found lost in on and of with my is near an'.split())

def text_scores(rows):
    counts = [tokens(r) for r in rows]
    df = Counter(w for c in counts for w in c)
    vectors = []
    for c in counts:
        weights = {w:n*(1+math.log((1+len(rows))/(1+df[w]))) for w,n in c.items()}
        norm = math.sqrt(sum(v*v for v in weights.values())) or 1
        vectors.append({w:v/norm for w,v in weights.items()})
    return [sum(v*vectors[0].get(w,0) for w,v in d.items()) for d in vectors[1:]]

WEIGHTS = dict(image=.6, text=.25, color=.1, place=.05)

def rank(query, candidates, weights=WEIGHTS):
    results = []
    only_images = weights == {'image':1}
    texts = [0]*len(candidates) if only_images else text_scores([query]+candidates)
    for r,t in zip(candidates, texts):
        scores = {} if only_images else {'text':t}
        if query['vec'] and r['vec']:
            scores['image'] = visual_score(query['vec'],r['vec'])
        elif only_images:
            continue
        for k in (() if only_images else ('color','place')):
            if query[k] and r[k]:
                scores[k] = float(query[k].casefold()==r[k].casefold())
        total = sum(weights.get(k,0) for k in scores)
        score = sum(weights.get(k,0)*v for k,v in scores.items())/(total or 1)
        results.append(dict(id=r['id'],score=round(score*100,1),
                            parts={k:round(v*100) for k,v in scores.items()}))
    return sorted(results,key=lambda r:-r['score'])

