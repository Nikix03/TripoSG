from pathlib import Path
def change(file,*pairs):
 p=Path(file)
 s=p.read_text(encoding='utf8')
 for a,b in pairs:
  assert a in s,a
  s=s.replace(a,b)
 p.write_text(s,encoding='utf8')
change('divine014.py',("front(x,y)-.48","front(x,y)-.1"),
 ("-1.6*gauss(x,y-112,10,3.4)","-1.75*gauss(x,y-112,10,3.4)-.85*gauss(x,y-114.3,6,1.2)"))
p=Path('divine014.py')
s=p.read_text()
s=s[:s.index("stroke('Cupid bow'")]+"""def petal(u,v):
 x,y,_=lip(u);a=sin(pi*u)**.66
 y+=(v-.44)*3.5*a
 return x,y,front(x,y)+.08-(.1+.66*sin(pi*v)**.7)*a
def lip_tone(u,v,p):
 c=mix('f99390','d55366',.72*(1-v))
 c=mix(c,'8e2f43',.84*exp(-((v-.405)/.094)**2))
 return mix(c,'fff8ee',.85*gauss(u-.5,v-.78,.095,.055))
grid('Lips · attached',petal,68,38,paint=lip_tone)
""" + s[s.index("for s in [-1,1]:ball('Nostril"):]
p.write_text(s,encoding='utf8')
change('locks.py',("h=1.26+1.24","h=1.56+.94"),("53*sin(t)*sin(a),70-59*cos(t),6-56*sin(t)*cos(a)","51.5*sin(t)*sin(a),70-58*cos(t),6-56.5*sin(t)*cos(a)"),
 ("(9,85,-47)","(9,85,-45)"),("(-3,66,-54)","(-3,66,-52)"),("(-5,50,-55)","(-5,50,-54)"),("(-4,73,-53)","(-4,73,-51)"))
change('figure.py',("(43,198,-63),(39,188,-55),(35,177,-45),(27,162,-35),(22,150,-19),(21,144,4),(20,147,26),(26,161,39),(38,189,47),(38,220,48)","(43,198,-65),(39,188,-57),(35,177,-41),(27,162,-27),(22,150,-13),(21,144,4),(20,150,24),(26,161,38),(38,189,44),(38,220,43)"))
