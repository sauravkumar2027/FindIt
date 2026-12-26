"""Each subfolder is one object. First photo = gallery, others = queries."""
import sys,time
from pathlib import Path
from matching import photo,rank
def row(p,label):
    return dict(id=label,vec=photo(p.read_bytes())[1],title='',description='',color='',place='')

def evaluate(groups):
    gallery=[row(files[0],i) for i,files in enumerate(groups)]
    ranks=[]
    start=time.perf_counter()
    for i,files in enumerate(groups):
        for file in files[1:]:
            results=rank(row(file,i),gallery,{'image':1})
            ranks.append(1+[r['id'] for r in results].index(i))
    elapsed=time.perf_counter()-start
    print(f'{len(groups)} objects, {len(ranks)} queries | image-only retrieval')
    for k in (1,3,5):
        if k<len(groups):
            print(f'Top-{k}: {sum(r<=k for r in ranks)}/{len(ranks)}')
    print(f'Mean time per query including decoding: {1000*elapsed/len(ranks):.1f} ms')

if __name__=='__main__':
    if len(sys.argv)>1:
        groups=[sorted(p for p in folder.iterdir() if p.suffix.lower() in ('.jpeg','.png','.jpg','.webp'))
                for folder in sorted(Path(sys.argv[1]).iterdir()) if folder.is_dir()]
        groups=[g for g in groups if len(g)>=2]
        if len(groups)<2:
            sys.exit('Provide at least two object folders with two or more photos each.')
    else:
        print('Synthetic illustration check only. Not a real-world accuracy estimate.')
        groups=[sorted((Path(__file__).parent/'demo').glob(f'{i}-*.jpg')) for i in range(6)]
    evaluate(groups)
