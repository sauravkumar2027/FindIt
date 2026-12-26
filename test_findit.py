"""Run with python -m unittest -v. The test creates a disposable database."""
import tempfile, os, unittest, secrets, sqlite3
from pathlib import Path
from datetime import date
from fastapi import HTTPException
from matching import rank, photo

class FindItTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        import app
        cls.token=app.active_db.set(Path(cls.temp.name)/'tests.db')
        app.init()
        cls.app=app

    @classmethod
    def tearDownClass(cls):
        cls.app.active_db.reset(cls.token)
        cls.temp.cleanup()

    def test_text_only(self):
        query=dict(title='Steel bottle',description='Black steel bottle',vec=None,color='',place='')
        rows=[dict(query,id=1,title='Headphones',description='Blue audio'),dict(query,id=2)]
        results=rank(query,rows)
        self.assertEqual(results[0]['id'],2)
        self.assertEqual(results[0]['score'],100)
        self.assertEqual(results[1]['score'],0)

    def test_embedding(self):
        data=(Path(__file__).parent/'demo'/'0-0.jpg').read_bytes()
        jpeg,vec=photo(data)
        self.assertEqual(len(vec),4*1664*4)
        self.assertTrue(jpeg.startswith(bytes([255,216])))

    def test_visual_only_alignment(self):
        import numpy as np
        a=np.eye(4,1664,dtype=np.float32)
        b=np.roll(a,1,axis=0).tobytes()
        other=np.roll(a,8,axis=1).tobytes()
        results=rank({'vec':a.tobytes()},[dict(id=1,vec=None),dict(id=2,vec=other),
                     dict(id=3,vec=other+b)],{'image':1})
        self.assertEqual([r['id'] for r in results],[3,2])
        self.assertEqual(results[0]['parts'],{'image':100})
        self.assertEqual(results[1]['score'],0)

    def test_uncertain_mask_fallback(self):
        import numpy as np
        from unittest.mock import patch
        from matching import foreground
        from PIL import Image
        path=Path(__file__).parent/'demo'/'0-0.jpg'
        with patch('matching.segmenter') as net:
            for value in (0,.55,1):
                net.run.return_value=[np.full((1,1,320,320),value)]
                result,isolated=foreground(path.read_bytes())
                self.assertFalse(isolated)
                with Image.open(path) as original:
                    self.assertEqual(result.tobytes(),original.convert('RGB').tobytes())

    def test_extra_photo(self):
        import base64
        a=self.app
        c=a.connect()
        self.addCleanup(c.close)
        data=(Path(__file__).parent/'demo'/'0-0.jpg').read_bytes()
        encoded=base64.b64encode(data).decode()
        with c:
            c.execute("INSERT INTO users(id,name) VALUES(55,'Demo')")
        d=dict(kind='Lost',title='Bag',category='Bags',day=str(date.today()),
               place='Lab',photos=[encoded,encoded])
        item=a.report(d,55,c)['id']
        original=a.image(item,c).body
        with self.assertRaises(HTTPException):
            a.more_views(item,{'photos':[encoded]},56,c)
        a.more_views(item,{'photos':[encoded]},55,c)
        self.assertEqual(a.image(item,c).body,original)
        self.assertEqual(a.image(item,c,2).body,original)
        self.assertTrue(a.preview(item,2,55,c)['isolated'])
        with self.assertRaises(HTTPException):
            a.preview(item,2,56,c)
    def test_missing_description(self):
        q=dict(title='Headphones',description='no',vec=None,color='',place='')
        rows=[dict(q,id=1,description='no case'),dict(q,id=2,description='noo')]
        scores=rank(q,rows)
        self.assertEqual(scores[0]['score'],100)
        self.assertLess(scores[1]['score'],100)

    def test_claim_permissions(self):
        a=self.app
        c=a.connect()
        self.addCleanup(c.close)
        with c:
            for i in range(1,4):
                c.execute('INSERT INTO users(id,name,email) VALUES(?,?,?)',(i,str(i),str(i)+'@example.test'))
            item=a.insert(c,1,dict(kind='Found',title='Book',category='Books',day=str(date.today()),
                                   description='Blue cover',place='Lab'),None)
        proof={'proof':'A small mark under the cover'}
        with self.assertRaises(HTTPException):
            a.claim(item,proof,1,c)
        a.claim(item,proof,2,c)
        a.claim(item,proof,3,c)
        with self.assertRaises(HTTPException):
            a.claim(item,proof,2,c)
        self.assertEqual(a.state(c,None)['claims'],[])
        self.assertIsNone(a.state(c,{'id':2})['claims'][0]['contact'])
        with self.assertRaises(HTTPException):
            a.review(1,'Approved',2,c)
        a.review(1,'Approved',1,c)
        self.assertEqual(a.state(c,{'id':2})['claims'][0]['contact'],'1@example.test')
        self.assertEqual(a.state(c,{'id':3})['claims'][0]['status'],'Rejected')
        self.assertIsNone(a.state(c,{'id':3})['claims'][0]['contact'])
        with self.assertRaises(HTTPException):
            a.close_report(item,3,c)
        a.close_report(item,1,c)
        self.assertEqual(a.state(c,None)['items'],[])
        self.assertEqual(a.state(c,None)['recovered'],1)

if __name__=='__main__':
    unittest.main()
