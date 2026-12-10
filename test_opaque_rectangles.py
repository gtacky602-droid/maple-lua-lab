"""Properties of the offline opaque-run optimizer, including holes and fallback."""
import random
import unittest
from tools.rect_decompose import largest, optimize, rasterize

RED,BLUE='#ac0013','#3764aa'
class OpaqueRectangleTests(unittest.TestCase):
    def check_grid(self,w,h,runs):
        original={'width':w,'height':h,'runs':runs}
        result,method,counts=optimize(original)
        self.assertEqual(rasterize(w,h,runs),rasterize(w,h,result['runs']))
        self.assertLessEqual(len(result['runs']),len(runs))
        return result,method,counts

    def test_holes_and_thin_features(self):
        rng=random.Random(447)
        for _ in range(50):
            pixels=[rng.choice([None,RED,BLUE]) for _ in range(48)]
            self.check_grid(8,6,[[i%8,i//8,1,1,c] for i,c in enumerate(pixels) if c])

    def test_prior_overpaint_and_fallback(self):
        original=[[0,0,5,5,RED],[1,1,3,3,BLUE]]
        result,method,_=self.check_grid(5,5,original)
        self.assertEqual(method,'existing')
        self.assertEqual(original,result['runs'])
        self.check_grid(2,2,[[0,0,2,2,RED],[0,0,2,2,BLUE]])
        self.check_grid(8,6,[])

    def test_semitransparent_rejected(self):
        with self.assertRaises(ValueError):
            self.check_grid(1,1,[[0,0,1,1,'#abc12380']])

    def test_maximum_area_against_exhaustive(self):
        rng=random.Random(294)
        for _ in range(40):
            points={(x,y) for y in range(5) for x in range(6) if rng.random()<.7}
            if not points: continue
            x,y,w,h=largest(points)
            self.assertTrue(all((xx,yy) in points for xx in range(x,x+w) for yy in range(y,y+h)))
            best=max((ww*hh for xx,yy in points for ww in range(1,7-xx) for hh in range(1,6-yy)
                      if all((i,j) in points for i in range(xx,xx+ww) for j in range(yy,yy+hh))))
            self.assertEqual(w*h,best)

if __name__=='__main__':
    unittest.main()
