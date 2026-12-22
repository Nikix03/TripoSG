from mathutils.bvhtree import BVHTree
# Small photographic set. Two linked rim lights, off for the studio comparison.
control(ctrl,'Retrato',0.,1.,'Acentos de luz del retrato 08. Usar con la cámara Beauty portrait.')
for name,location,color,power in [('Rose edge',(-.55,.21,1.80),(1,.18,.45),26.),('Sky edge',(.47,.27,1.67),(.24,.59,1.),24.)]:
 light=bpy.data.lights.new(name,'AREA');light.shape='DISK';light.size=.37;light.color=color
 ob=bpy.data.objects.new(name,light);scene.collection.objects.link(ob);ob.location=location
 ob.rotation_euler=(Vector((0.,-.03,1.59))-ob.location).to_track_quat('-Z','Y').to_euler()
 curve=drive(light,'energy',ctrl,'Retrato');curve.driver.expression='amount * '+str(power)
scene.camera=bpy.data.objects['Portrait']
bpy.data.objects['Beauty portrait'].data.ortho_scale=.486
bpy.data.objects['Beauty portrait'].location.z+=.014
text=bpy.data.texts.new('LEER · Controles de estilo')
text.write('NIKI 014.1  /  DIVINE BEAUTY\n\nSelecciona 00 · BEAUTY | Controles en el esquema.\nEn Propiedades del objeto, abre Propiedades personalizadas.\nEstilo   0 Original 014    1 Sweet    2 Divine    3 Glamour\nSonrisa en 0 relaja las comisuras. Valor de presentación 0.72.\nContorno, Mirada, Labios, Color, Cabello y Anatomia son intensidades independientes.\nLa cámara Portrait sirve para comparar. Beauty portrait usa Retrato en 1.\nF12 muestra los colores finales. La vista sólida aproxima los colores.\nNo se necesitan scripts al abrir. No hay rig ni visemas.')
save('Niki_014_1_Divine_Beauty.blend')
render('02_Face_After')
render('03_Face_Profile','Perfil facial')
render('04_Face_ThreeQuarter','Giro facial')
choose(1);render('A_Sweet')
choose(3);render('C_Glamour')
choose(2);ctrl['Sonrisa']=0.;ctrl.update_tag();bpy.context.view_layer.update();render('Neutral')
ctrl['Sonrisa']=.72;ctrl['Retrato']=1.;ctrl.update_tag();bpy.context.view_layer.update()
render('08_Beauty_Portrait','Beauty portrait',(1080,1350),28)
ctrl['Retrato']=0.;ctrl.update_tag();bpy.context.view_layer.update()
for label,cam in [('05_Body_Front','Full figure'),('06_Body_Side','Side'),('07_Body_Back','Back'),('09_Body_ThreeQuarter','Three quarter'),('10_Eyes','Eyes'),('11_Hair','Waves')]:
 render(label,cam,(864,1080),16)
