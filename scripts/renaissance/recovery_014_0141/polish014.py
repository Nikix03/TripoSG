from pathlib import Path
def edit(name,corrections):
 path=Path(name)
 text=path.read_text(encoding='utf-8-sig')
 for a,b in corrections:
  assert a in text,a
  text=text.replace(a,b)
 path.write_text(text,encoding='utf8')
edit("divine014.py",[
 ("'AgX - Medium High Contrast'","'AgX - Medium High Contrast';scene.view_settings.exposure=-.32"),
 ("'ffb6a3'","'ffa990'"),("'ffc2ad'","'ffb99e'"),("13,7)*.62","15,8)*.68"),
 ("y=73-3.9*sin(t*pi*.84)+t*.4","y=72-2.2*sin(t*pi*.91)+t*1.3"),
 ("(dy+6)/9","(dy+3)/9"),("r<.405","r<.44"),("base*=.88","base*=.95"),("86.4","86.8"),("1.5*t+(-6.8","1.1*t+(-7.15"),
 ("(1.17 if up else .22)","(1.55 if up else .15)"),("for i in range(4):","for i in range(5):"),(".78+i*.065",".67+i*.078"),
 ("s*t*(2+i*.85)","s*t*(1.2+i*.9)"),("y-(2+i*.55)*t**1.7","y-(3.3+i*.12)*t**1.45"),
 ("*.93,mat('Rose'","*1.14,mat('Rose'"),("112.8-1.45","112.8-1.22"),("-.2,-.79","-.13,-.93"),
 ("(s*1.65,101.1","(s*1.25,101.1"),("(.5,.24,.3)","(.3,.18,.23)"),
 ("lambda t:1.15*(1-t)**1.4","lambda t:.95*(1-t)**1.75"),
 ("color=(.28,.264,.31)","color=(.34,.315,.37)")])
edit("locks.py",[
 ("'ffda96','fff2c1',.45+.23*cos(index*4)","'f9ad6c','ffe7a2',.48+.34*cos(index*4)"),
 ("'ffdda6','ed9e74'","'ffc787','d67d58'"),("p[1]-112)/150","p[1]-96)/137"),("16,4","16,4") if False else ("n=count*8;k=16","n=count*11;k=24"),
 ("'ffa685',.13+.13*abs(x)","'d8705e',.045+.22*abs(x)**3"),
 ("c*=.82+.17*abs(y)+.06*cos(10*a)+.16*exp(-((u-.36)/.075)**2)","c*=.64+.30*abs(y)+.105*cos(10*a)+.06*sin(7*a)+.31*exp(-((p[1]-48-3*x)/6)**2)"),
 ("(59,85,-19),(68,82,-14)],11","(58,83,-19),(67,77,-14)],9"),
 ("(6,20,-30),(6,38,-48),(8,56,-54),(5,72,-53),(-1 if s>0 else 7,83 if s>0 else 77,-48)],8.8","(6,20,-30),(7,38,-48),(9 if s<0 else 5,56,-54),(6 if s<0 else 2,70,-53),(8 if s<0 else -4,76 if s<0 else 84,-48)],7.5"),
 ("(48,73,-31)","(48,69,-31)"),("40,80,-37","42,77,-37"),
 ("(35,139,-27),(45,167,-40),(42,187,-54)],6.6","(34,139,-28),(45,164,-45),(40,182,-55)],5.6"),
 ("(52+52*sin","(52+57*sin"),("h=258+38","h=272+32"),("10+4*sin(a),6","11.5+4*sin(a),6.5"),
 ("'ff207e' if s<0 else '29c9fa'","'ff007d' if s<0 else '00bafc'"),
 ("'ff3589' if s<0 else '41d3ff'","'ff007a' if s<0 else '00caff'"),
 ("(118-r,217,27+i*5)","(128-r,217,27+i*5)"),("(111-r,251,33+i*7)","(117-r,251,33+i*7)")])
edit("figure.py",[
 ("if mode!='anatomy':exec","if mode!='anatomy':exec((out/'ornament.py').read_text(encoding='utf8'))\nif mode!='anatomy':exec"),
 ("a.spaces.active.shading.color_type='MATERIAL'","a.spaces.active.shading.color_type='VERTEX'"),
 ("(x<62)&((z< -20)|(z>18)|(x<59))","(x<61)&((z< -24)|(z>20)|(x<59))"),
 ("(41,195,-62),(39,188,-53)","(43,198,-63),(39,188,-55)"),
 ("(42,217,43)","(38,220,48)"),
 ("'fff0f8'","'ffe1fa'"),("y>=first","y>=first")])
edit("beauty.py",[("scene.camera=facecam","scene.camera=bodycam"),("scene.view_layers[0]","scene.view_layers[0]")])
