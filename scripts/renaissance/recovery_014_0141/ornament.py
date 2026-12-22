group('08 · Keepsakes')
gold=mat('Amber gold','e59436',.26)
gold.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value=.72
for s in (-1,1):
 tube('Fine chain',[(s*x,y,z) for x,y,z in [(0,162,-31),(14,156,-23),(20,150,-12),(21,146,4),(18,147,24),(0,150,34)]],.85,gold)
 tube('Branch',[(0,173,-40),(s*2,169,-38),(s*5,168,-37),(s*7,165,-35)],.63,gold)
 tube('Branch',[(0,174,-41),(s*3,172,-39),(s*6,172,-39),(s*9,170,-38)],.6,gold)
 tube('Root',[(0,176,-42),(s*4,178,-43),(s*6,179,-44)],.62,gold)
 ball('Pearl',(s*43,102,-18),(2.4,2.4,2.4),gold)
 tube('Drop',[(s*43,102,-18),(s*44,111,-21),(s*44,117,-24)],.56,gold)
 ball('Teardrop',(s*44,117,-25),(2.4,5,2.5),mat('Jewel','ee237d' if s<0 else '00b7f6',.21))
tube('Tree',[(0,181,-45),(0,176,-42),(-.6,172,-39),(0,167,-36),(0,162,-33)],.83,gold)
tube('Medallion',[(10*cos(a),171+9.4*sin(a),-39-6.1*sin(a)) for a in np.linspace(0,2*pi,23)],1.1,gold)
