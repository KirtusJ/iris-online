"""Survey ordinary walking routes and partition density on each Blacklights floor.

The half-metre plan uses the authored collision boxes, a 0.3 m walking margin,
and standing height at each floor. Swept character and stair results belong to
the multiplayer physics trial.
"""
import json
import math
from collections import deque
from pathlib import Path
from blacklights_architecture import DECK, SPIRAL

ROOT = Path(__file__).resolve().parents[1]
STEP, RADIUS = .5, .30
NX, NY = 192, 136


def cells(x,y,w,d):
    i0=max(0,math.floor((x-w/2+48)/STEP))
    i1=min(NX,math.ceil((x+w/2+48)/STEP))
    j0=max(0,math.floor((y-d/2+34)/STEP))
    j1=min(NY,math.ceil((y+d/2+34)/STEP))
    for j in range(j0,j1):
        for i in range(i0,i1):
            yield i,j,-48+(i+.5)*STEP,-34+(j+.5)*STEP


def survey(tree,base):
    support=set()
    blocked=set()
    for ent in tree.values():
        parts=ent["Components"]
        collider=next((c for c in parts.values() if c["$type"]=="EditorColliderComponent"),None)
        if not collider: continue
        tr=parts["Component_[1]"]["Transform Data"]
        x,y,z=tr["Translate"]
        w,d,h=collider["ShapeConfiguration"]["Box"]["Configuration"]
        rx,ry,rz=tr.get("Rotate",(0,0,0))
        if rx or ry: continue  # Survey the level routes without the ramp shortcuts.
        if abs(z+h/2-base)<.04:
            out=support
            # Union tops before checking the edge. Insetting each rectangle
            # individually invents gaps at flush seams and both bridgeheads.
        elif z-h/2<base+1.7 and z+h/2>base+.31:
            out=blocked
            w,d=w+2*RADIUS,d+2*RADIUS
        else: continue
        c,s=math.cos(math.radians(rz)),math.sin(math.radians(rz))
        for i,j,px,py in cells(x,y,abs(w*c)+abs(d*s),abs(w*s)+abs(d*c)):
            dx,dy=px-x,py-y
            if abs(dx*c+dy*s)<=w/2+1e-7 and abs(-dx*s+dy*c)<=d/2+1e-7:
                out.add((i,j))
    return {(i,j) for i,j in support-blocked if
            all(p in support for p in ((i-1,j),(i+1,j),(i,j-1),(i,j+1)))}


def survey_cell(x,y):
    return math.floor(x/STEP),math.floor((68-y)/STEP)


def distances(start,walkable):
    if start not in walkable: raise ValueError(f"unsupported start {start}")
    dist={start:0}
    queue=deque([start])
    while queue:
        x,y=queue.popleft()
        for p in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
            if p not in dist and p in walkable:
                dist[p]=dist[(x,y)]+1
                queue.append(p)
    return dist


def outside(space,rects):
    def inside(cell):
        x=(cell[0]+.5)*STEP
        y=68-(cell[1]+.5)*STEP
        return any(a<=x<=b and c<=y<=d for a,b,c,d in rects)
    return {cell for cell in space if not inside(cell)}


def check_crosses(walkable,upper):
    # Seal the destinations (the court, towers, and Spiral). A transition
    # between cross ends would then reveal a bypass around a junction wall.
    shut=[(21,75,13,55),SPIRAL]
    for x,y in ((6,6),(6,62),(90,62)):
        shut.append((x-4.38,x+4.38,y-4.38,y+4.38))
    sides=outside(walkable,shut)
    tests=[
        ("north",(12,6.38),(72,8 if upper else 4.6),
         (37.4,38.6,7.1,12.8) if upper else (37.4,38.6,2.5,6.7)),
        ("east",(84,24) if upper else (91.5,21.8),(90.38,56),
         (81.5,86.5,25.3,26.7) if upper else (89.6,93.5,22.3,23.7)),
        ("south",(12,62.38),(84,61.62),
         (28.3,29.7,55.5,61.0) if upper else (28.3,29.7,62.2,66.0)),
        ("west",(5.62,11.5),(6.38,56),
         (7.4,12.6,25.3,26.7) if upper else (6.6,10.4,27.3,28.7)),
    ]
    origins={name:survey_cell(*xy) for name,xy,_,_ in tests}
    for name,start,end,break_at in tests:
        start,end=survey_cell(*start),survey_cell(*end)
        connected=distances(start,sides)
        if end not in connected or any(p in connected for s,p in origins.items() if s!=name):
            raise ValueError(f"{name}: cross ends fail to meet exclusively at the designated junctions")
        alternate=end in distances(start,outside(sides,[break_at]))
        if alternate==upper:
            raise ValueError(f"{name}: main-hall closure produced the wrong floor connectivity")
    print("All four crosses join only at designated destinations; four "+
          ("upper main-hall cuts sever their sides" if upper else "lower main-hall cuts retain bypasses"))


def main():
    path=ROOT/"Levels/Blacklights/Blacklights.prefab"
    tree=json.loads(path.read_text())["Entities"]
    foundation=next(e for e in tree.values() if e["Name"]=="Labyrinth foundation")
    assert foundation["Components"]["Component_[3]"]["ShapeConfiguration"]["Box"]["Configuration"][:2]==[96,68]
    for label,z,start,targets in (
        ("Overgrid",DECK,(59.35,57),{"north bridgehead":(59.35,10),"west bend":(10,25),
             "north gallery":(30.5,10.7),"east bend":(83.5,44),"south hall":(38,58.6),
             "spiral rim":(93,6.2)}),
        ("Labyrinth",0,(45,46),{"J1":(6,6),"J2":(6,62),"J3":(90,62),
             "spiral base":(89.4,10),"Catwalk":(45,61.7),"courtyard":(48,34)})):
        walkable=survey(tree,z)
        check_crosses(walkable,z==DECK)
        lengths=distances(survey_cell(*start),walkable)
        for name,xy in targets.items():
            n=lengths.get(survey_cell(*xy))
            if n is None: raise ValueError(f"{label} cannot reach {name} along ordinary level floor")
            print(f"{label} to {name}: {n*STEP:.1f} m on 4-way plan")
        print(f"{label}: {len(lengths)*STEP**2:.1f} square metres connected to spawn on this survey")


if __name__=="__main__":
    main()

