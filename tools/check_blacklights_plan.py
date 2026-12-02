"""Survey ordinary walking routes and partition density on each Blacklights floor.

The half-metre plan uses the authored collision boxes, a 0.3 m walking margin,
and standing height at each floor. Swept character and stair results belong to
the multiplayer physics trial.
"""
import json
import math
from collections import deque
from pathlib import Path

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
            if abs(dx*c+dy*s)<=w/2 and abs(-dx*s+dy*c)<=d/2:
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


def main():
    path=ROOT/"Levels/Blacklights/Blacklights.prefab"
    tree=json.loads(path.read_text())["Entities"]
    foundation=next(e for e in tree.values() if e["Name"]=="Labyrinth foundation")
    assert foundation["Components"]["Component_[3]"]["ShapeConfiguration"]["Box"]["Configuration"][:2]==[96,68]
    for label,z,start,targets in (
        ("Overgrid",5,(59.35,57),{"north bridgehead":(59.35,10),"west bend":(10,25),
             "north gallery":(28,11.6),"east bend":(83.5,44),"south hall":(38,56.6),
             "spiral rim":(84.5,8)}),
        ("Labyrinth",0,(45,46),{"J1":(6,6),"J2":(6,62),"J3":(90,62),
             "spiral base":(89,6.5),"Catwalk":(45,61.7),"courtyard":(48,34)})):
        walkable=survey(tree,z)
        lengths=distances(survey_cell(*start),walkable)
        for name,xy in targets.items():
            n=lengths.get(survey_cell(*xy))
            if n is None: raise ValueError(f"{label} cannot reach {name} along ordinary level floor")
            print(f"{label} to {name}: {n*STEP:.1f} m on 4-way plan")
        print(f"{label}: {len(lengths)*STEP**2:.1f} square metres connected to spawn on this survey")


if __name__=="__main__":
    main()

