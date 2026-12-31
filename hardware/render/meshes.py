# SPDX-License-Identifier: MIT
"""The camera's parts as meshes for studio.py: OUT=DIR/case freecadcmd meshes.py; for the milled body MODEL=body OUT=DIR/body"""
import json,os,FreeCAD as App, MeshPart, sys
R=os.environ['OUT']                                    # a folder; gets a mesh per part and parts.json
doc=App.openDocument(os.path.join(os.path.dirname(os.path.abspath(sys.argv[-1])),'../case/'+os.environ.get('MODEL','case')+'.FCStd')); out=[]
for o in doc.Objects:
    if not hasattr(o,'Shape') or o.Shape.isNull(): continue
    m=MeshPart.meshFromShape(Shape=o.Shape,LinearDeflection=.05,AngularDeflection=.2,Relative=False); m.write(f'{R}/{o.Name}.stl')
    b=o.Shape.BoundBox; f=getattr(o,'Far',None)
    out.append(dict(name=o.Name,paint=list(o.Paint) if hasattr(o,'Paint') else None,far=[f.x,f.y,f.z] if f else [0,0,0],box=[round(v,1) for v in (b.XMin,b.YMin,b.ZMin,b.XMax,b.YMax,b.ZMax)],n=m.CountFacets))
json.dump(out,open(f'{R}/parts.json','w'))
for p in out: print(p['name'],[round(v,2) for v in p['paint'][:3]] if p['paint'] else None,p['far'],p['box'],p['n'])
sys.stdout.flush(); os._exit(0)
