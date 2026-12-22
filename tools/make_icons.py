"""Draws the toolbar icons into Images/ (run from the repo root; optional argument = folder for preview pictures).
Needs Pillow."""
import math, sys
from PIL import Image, ImageDraw
S = 8                       # supersampling
GRAY=(80,80,80,255); DOT=(95,95,95,255); RED=(214,40,40,255); BLUE=(40,100,200,255)
GREEN_F=(110,200,130,255); GREEN_O=(35,130,55,255); ORANGE_F=(248,195,105,255); ORANGE_O=(200,120,20,255)
WHITE=(255,255,255,255)

class Cv(object):
    def __init__(self):
        self.im = Image.new('RGBA', (16*S, 16*S), (0,0,0,0)); self.d = ImageDraw.Draw(self.im)
    def p(self, pt): return (pt[0]*S, pt[1]*S)
    def line(self, a, b, col, w=1.2): self.d.line([self.p(a), self.p(b)], fill=col, width=int(w*S))
    def poly(self, pts, fill, outline=None):
        self.d.polygon([self.p(q) for q in pts], fill=fill)
        if outline:
            for i in range(len(pts)): self.line(pts[i], pts[(i+1)%len(pts)], outline, 1.0)
    def dot(self, c, r, col):
        self.d.ellipse([ (c[0]-r)*S,(c[1]-r)*S,(c[0]+r)*S,(c[1]+r)*S ], fill=col)
    def hdot(self, c, r):
        self.d.ellipse([(c[0]-r)*S,(c[1]-r)*S,(c[0]+r)*S,(c[1]+r)*S], fill=WHITE, outline=(50,50,50,255), width=int(0.9*S))
    def rect(self, a, b, fill, outline=None):
        self.d.rectangle([a[0]*S,a[1]*S,b[0]*S,b[1]*S], fill=fill, outline=outline, width=S if outline else 0)
    def arrowhead(self, tip, frm, col, size=2.6):
        dx,dy = tip[0]-frm[0], tip[1]-frm[1]; l=math.hypot(dx,dy); dx/=l; dy/=l
        bx,by = tip[0]-dx*size, tip[1]-dy*size; nx,ny = -dy*size*0.55, dx*size*0.55
        self.poly([tip,(bx+nx,by+ny),(bx-nx,by-ny)], col)
    def dashed(self, a, b, col, dash=2.0, gap=1.5, w=1.3):
        l=math.hypot(b[0]-a[0],b[1]-a[1]); ux,uy=(b[0]-a[0])/l,(b[1]-a[1])/l; t=0
        while t<l:
            e=min(t+dash,l); self.line((a[0]+ux*t,a[1]+uy*t),(a[0]+ux*e,a[1]+uy*e),col,w); t+=dash+gap
    def save(self, path): self.im.resize((16,16), Image.LANCZOS).save(path)

def area12(path):
    c=Cv(); c.poly([(1.5,9.8),(14.2,4.9),(14.2,14.5),(1.5,14.5)], GREEN_F)
    c.line((1.5,14.5),(1.5,9.8),GREEN_O,1.0); c.line((1.5,14.5),(14.2,14.5),GREEN_O,1.0)
    c.line((1.5,9.8),(13.2,5.3),GRAY,1.3)
    c.hdot((4.6,8.5),1.6); c.dot((10.2,6.4),2.0,RED)
    c.arrowhead((15.2,4.5),(11.5,5.9),RED,2.6); c.save(path)
def areaa1(path):
    c=Cv(); c.poly([(1.5,9.8),(14.2,4.9),(14.2,14.5),(1.5,14.5)], ORANGE_F)
    c.line((1.5,14.5),(1.5,9.8),ORANGE_O,1.0); c.line((1.5,14.5),(14.2,14.5),ORANGE_O,1.0)
    c.line((1.5,9.8),(13.2,5.3),GRAY,1.3)
    c.hdot((2.9,9.2),1.4); c.hdot((6.6,7.8),1.4); c.dot((10.6,6.2),2.0,RED)
    c.arrowhead((15.2,4.5),(11.8,5.8),RED,2.6); c.save(path)
def straight(path):
    c=Cv(); c.line((1,10.2),(15,4.8),GRAY,1.3)
    c.hdot((3.6,9.2),1.5); c.hdot((8.6,7.3),1.5)
    c.dot((13,13),1.9,RED); c.line((13,11),(13,8),RED,1.2); c.arrowhead((13,5.9),(13,9.5),RED,2.6)
    c.save(path)
def slide(path):
    c=Cv(); a=(2.2,12.2); b=(13.8,4.3); c.line(a,b,BLUE,1.4)
    c.arrowhead((0.8,13.2),(4.5,10.7),BLUE,3.0); c.arrowhead((15.2,3.3),(11.5,5.8),BLUE,3.0)
    c.dot((8,8.25),2.1,RED); c.save(path)
def guide(path):
    c=Cv()
    c.rect((3,1.2),(12,3.6),(100,100,115,255)); c.rect((3,1.2),(5.4,7.2),(100,100,115,255)); c.rect((9.6,1.2),(12,7.2),(100,100,115,255))
    c.rect((3,5.8),(5.4,7.6),RED); c.rect((9.6,5.8),(12,7.6),BLUE)
    c.dashed((0.8,14.2),(15.2,10.4),BLUE,2.0,1.4,1.4); c.save(path)
def clear(path):
    c=Cv(); c.dashed((0.8,12.8),(15.2,8.2),(120,120,120,255),2.0,1.4,1.4)
    c.line((3.5,3.2),(12.5,12.8),RED,2.0); c.line((12.5,3.2),(3.5,12.8),RED,2.0); c.save(path)
def readarea(path):
    c=Cv(); c.poly([(1.2,12.2),(2.2,4.6),(7.4,3.4),(7.4,12.2)],GREEN_F,GREEN_O)
    c.line((8.0,8),(9.6,8),GRAY,1.3); c.arrowhead((11.0,8),(8.8,8),GRAY,2.6)
    c.rect((11.2,5.0),(15.0,11.0),WHITE,GRAY); c.line((13.1,6.3),(13.1,9.7),GRAY,1.0); c.save(path)

def area_axis(path, vertical):
    """Polygon with a pointed vertex and a red arrow showing the direction it moves.
    vertical: notch on top, arrow up/down. horizontal: the same drawing turned 90 degrees."""
    c=Cv()
    BLUE_F=(150,195,240,255); BLUE_O=(40,100,200,255)
    T=(lambda x,y:(x,y)) if vertical else (lambda x,y:(y,x))
    def L(a,b,col,w): c.line(T(*a),T(*b),col,w)
    c.poly([T(1.5,8.0),T(5.5,10.5),T(8,8),T(10.5,10.5),T(14.5,8.0),T(14.5,14.5),T(1.5,14.5)], BLUE_F)
    L((1.5,14.5),(1.5,8.0),BLUE_O,1.0); L((14.5,14.5),(14.5,8.0),BLUE_O,1.0); L((1.5,14.5),(14.5,14.5),BLUE_O,1.0)
    for a_,b_ in (((1.5,8.0),(5.5,10.5)),((5.5,10.5),(8,8)),((8,8),(10.5,10.5)),((10.5,10.5),(14.5,8.0))):
        L(a_,b_,GRAY,1.3)
    L((8,8),(8,3.2),RED,1.3)
    c.arrowhead(T(8,0.9),T(8,4.4),RED,2.6)
    c.dot(T(8,8),1.9,RED)
    c.save(path)


names=dict(area_12=area12,area_a1=areaa1,straight=straight,slide=slide,guide=guide,clear=clear,readarea=readarea,area_v=lambda p: area_axis(p,True),area_h=lambda p: area_axis(p,False))
for n,f in names.items(): f('Images/%s.png'%n)
import shutil; shutil.copy('Images/area_12.png','Images/icon.png')
order=['readarea','area_12','area_a1','area_v','area_h','straight','slide','guide','clear']
sheet=Image.new('RGBA',(len(order)*16*12+ (len(order)+1)*10, 16*12+20),(255,255,255,255))
for i,n in enumerate(order):
    im=Image.open('Images/%s.png'%n).convert('RGBA').resize((192,192),Image.NEAREST)
    sheet.alpha_composite(im,(10+i*(192+10),10))
if len(sys.argv) > 1:
    sheet.save('%s/icons_preview.png'%sys.argv[1])
# true-size strip (what ArcMap shows) enlarged x3 smooth-free
strip=Image.new('RGBA',(len(order)*20,20),(240,240,240,255))
for i,n in enumerate(order): strip.alpha_composite(Image.open('Images/%s.png'%n).convert('RGBA'),(2+i*20,2))
if len(sys.argv) > 1:
    strip.resize((strip.width*4,strip.height*4),Image.NEAREST).save('%s/icons_strip.png'%sys.argv[1])
