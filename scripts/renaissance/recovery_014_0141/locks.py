group('06 · Scalp and fringe')
def scalp(u,v):
 a=v*2*pi
 # End the front surface under the fringe and wrap behind ears.
 h=1.56+.94*min(1,(1-cos(a))**1.4)
 t=.002+u*h
 return 53*sin(t)*sin(a),70-59*cos(t),6-(56.5+5.8*sin(a)**2)*sin(t)*cos(a)
grid('Crown',scalp,46,112,loop=True,paint=lambda u,v,p:mix('ffc787','d67d58',u*.6))
def lock(name,points,width,depth,axis,tip=None,index=0):
 count=len(points)-1
 n=count*11;k=24
 pts=[];cs=[];fs=[]
 base=mix('f9ad6c','ffe7a2',.48+.34*cos(index*4))
 for i in range(n+1):
  u=i/n;t=u*count
  mid=smooth(points,t)
  tangent=Vector(smooth(points,min(count,t+.01))-smooth(points,max(0,t-.01))).normalized()
  across=tangent.cross(Vector(axis)).normalized()
  normal=across.cross(tangent).normalized()
  angle=.28*sin(t*.8+index) if tip else .11*sin(t)
  w=across*cos(angle)+normal*sin(angle);z=normal*cos(angle)-across*sin(angle)
  factor=max(.009,(.27+.73*min(1,u*5)**.55)*(1-u**3.4)**.8)
  if not tip:factor*=1-.17*u
  for j in range(k):
   a=2*pi*j/k
   x=cos(a);y=sin(a)
   p=mid+np.array(w)*(width*factor*x)+np.array(z)*(depth*factor*(y-.22*x*x))
   pts.append(p)
   blend=max(0,min(1,(p[1]-96)/137)) if tip else 0
   c=mix(base,tip or base,blend*blend*(3-2*blend))
   c=mix(c,'d8705e',.045+.22*abs(x)**3)
   c*=.64+.30*abs(y)+.105*cos(10*a)+.06*sin(7*a)+.31*exp(-((p[1]-48-3*x)/6)**2)
   cs.append(c)
   if i:
    l=i*k+j;r=i*k+(j+1)%k
    fs.append((l-k,r-k,r,l))
 fs+= [list(range(k)),list(range(n*k,(n+1)*k))]
 obj=mesh(name,pts,fs,pig,cs)
 mod=obj.modifiers.new('Silk','SUBSURF');mod.levels=1;mod.render_levels=1
for s in (-1,1):
 def strand(name,path,w,d,axis=(0,0,-1),color=None,i=0):
  lock(name,[(s*x,y,z) for x,y,z in path],w,d,(s*axis[0],axis[1],axis[2]),color,i)
 strand('Curtain',[(1,12,0),(10,16,-21),(15,27,-40),(16,46,-51),(20,60,-51),(29,74,-47),(42,77,-37)],12,4.6,i=1)
 strand('Temple underlayer',[(5,13,2),(21,17,-18),(35,30,-35),(41,52,-37),(48,72,-26),(53,99,-16),(47,118,-14)],10,4.5,(.7,0,-1),i=5)
 strand('Temple sweep',[(4,13,4),(22,16,-10),(32,29,-32),(37,51,-42),(48,69,-33),(56,79,-19),(68,79,-14)],8,5,(.45,0,-1),i=2)
 strand('Part',[(3,15,-4),(6,19,-28),(9 if s<0 else 2,38,-46),(11 if s<0 else 2,56,-52),(12 if s<0 else 6,69,-51),(15 if s<0 else 10,72 if s<0 else 76,-47)],7.1,3.6,i=3)
 strand('Wisp',[(9,19,-25),(19,37,-50),(26,61,-49),(40,78,-40),(52,92,-34)],1.5,1,i=5)
 strand('Cheek frame',[(24,20,-12),(39,46,-29),(40,72,-31),(44,92,-27),(36,114,-22),(33,137,-24),(40,156,-36),(40,172,-44),(34,181,-49)],5.6,4,(.34,0,-1),i=7)
 strand('Temple curl',[(28,22,0),(45,46,-14),(50,79,-12),(62,100,-5),(57,119,-9),(53,124,-14)],5.5,3,(.5,0,-1),i=6)
 strand('Filament',[(33,28,-7),(48,70,-24),(56,87,-18),(68,101,-15),(49,127,-22),(37,151,-28)],1,.7,i=4)
lock('Forelock',[(1,12,-2),(-5,18,-28),(-7,33,-46),(-5,50,-54),(-3,66,-52),(2,78,-50),(9,85,-45)],8.9,3.5,(0,0,-1),index=2)
lock('Parting glint',[(2,17,-29),(-9,33,-49),(-9,50,-57),(-4,73,-51),(3,85,-48)],1.05,.75,(0,0,-1),index=1)
group('07 · Cascades')
for s in (-1,1):
 for i in range(10):
  a=(i+.52)*pi/20;sa=sin(a);ca=cos(a)
  tip='ff007d' if i<6 or s<0 else '00bafc'
  if i in (1,4,7):tip='ff5c9b' if i<6 or s<0 else '74e4fd'
  h=272+32*sin(2.34*i+.42*s)+22*sa
  pts=[(4*sa,12,8+4*ca),(27*sa,17,6+30*ca),(48*sa,39,6+49*ca),(54*sa,70,8+55*ca),(53*sa,100,13+51*ca)]
  for j in range(1,10):
   t=j/9;y=100+(h-100)*t
   x=(52+57*sin(t*pi*.71)**1.3)*sa+(5+10*t)*sin(t*9.5+i*.46)*(.45+.55*sa)
   z=18+47*ca+44*sin(t*pi*.69)+13*sin(t*9+i*.8)+12*t
   if i>=7:z-=t*(i-6)*13
   pts.append((x,y,z))
  strand('Wave %02d'%i,pts,11+4*sin(a),6.3,(sa,0,ca),tip,i)
  if i%2==0:
   strand('Accent',[(x+sa*(5+4*sin(j)),y,z+ca*(7+3*sin(j))) for j,(x,y,z) in enumerate(pts)],1.6,1.15,(sa,0,ca),tip,i+3)
 for i in range(4):
  r=i*5;tip='ff007a' if s<0 else '00caff'
  strand('Side cascade',[(18,17,7),(42,33,1),(52,70,0),(50,108,3),(61+r,148,19+i*4),(84+r,180,16+i*5),(128-r,217,27+i*5),(117-r,251,33+i*7),(100-r,274+i*7,28),(111-r,291+i*9,12)],9-i*1.3,4.8,(.25,0,-1),tip,i)
 strand('Flyaway',[(42,42,1),(53,108,7),(87,160,21),(89,184,13),(128,219,25),(120,251,16),(124,262,21)],1.3,.9,(0,0,-1),tip,2)
