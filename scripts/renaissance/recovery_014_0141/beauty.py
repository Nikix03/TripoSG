cams=[bodycam,camera('Side',450,985,90),camera('Back',450,985,180),camera('Three quarter',450,985,39),facecam,camera('Waves',164,390,165),camera('Eyes',87,118)]
labels=['01_Front','02_Side','03_Back','04_ThreeQuarter','05_Face','06_Hair','07_Eyes']
scene.camera=bodycam
scene.cycles.samples=14
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Niki_014_Beauty_Master.blend'))
for i in [4,0,3,5,1,2,6]:render(labels[i],cams[i])
render('Portrait34',camera('Face angle',85,180,37))
render('Portrait90',camera('Side close',85,185,90))
scene.view_layers[0].material_override=clay
for name,cam in zip(labels,cams):render('Clay'+name,cam)
