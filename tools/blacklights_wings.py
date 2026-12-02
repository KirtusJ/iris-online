"""Build an owner-input route through the larger galleries and all six lower portals."""
import json
import math
from collections import deque
from blacklights_architecture import DECK
from pathlib import Path
import re
ROOT=Path(__file__).resolve().parents[1]

# The survey grid is in world coordinates. Explicit stops at interior and exterior
# portal centres preserve the topology even when two ways to an endpoint are open.
TOWERS=(("J1",6,6,"east","south"),("J2",6,62,"north","east"),
        ("J3",90,62,"west","north"))
WINGS=(("west_bend",10,25),("north",30.5,10.7),("north_bend",64,5),("spiral",93,6.2))


def world(cell):
    from check_blacklights_plan import STEP
    return -48+(cell[0]+.5)*STEP,-34+(cell[1]+.5)*STEP


def line(a,b):
    n=max(1,math.ceil(math.dist(a,b)*4))
    for i in range(n+1):
        x=a[0]+(b[0]-a[0])*i/n
        y=a[1]+(b[1]-a[1])*i/n
        yield math.floor(x+.5),math.floor(y+.5)


def path(start,end,space):
    if start not in space or end not in space: raise ValueError(f"unsupported route {start} -> {end}")
    parents={start:None}
    pending=deque([start])
    while end not in parents and pending:
        x,y=pending.popleft()
        for nxt in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
            if nxt in space and nxt not in parents:
                pending.append(nxt)
                parents[nxt]=(x,y)
    if end not in parents: raise ValueError(f"no walking route {start} -> {end}")
    chain=[end]
    while chain[-1]!=start: chain.append(parents[chain[-1]])
    chain.reverse()
    result=[]
    i=0
    while i<len(chain)-1:
        last=i+1
        for j in range(i+2,len(chain)):
            if not all(k in space for k in line(chain[i],chain[j])): break
            last=j
        result.append(chain[last])
        i=last
    return result


def portal(x,y,side,d):
    dx,dy={"north":(0,-1),"south":(0,1),"west":(-1,0),"east":(1,0)}[side]
    shift=.38 if side in ("east","north") else -.38
    return x+dx*d+abs(dy)*shift,y+dy*d+abs(dx)*shift


def route_data(perch=False):
    from check_blacklights_plan import survey, survey_cell
    tree=json.loads((ROOT/"Levels/Blacklights/Blacklights.prefab").read_text())["Entities"]
    routes={}
    for seat,base,start in (("upper",DECK,(59.35,57)),("lower",0,(45,46))):
        positions=[]
        terrain=survey(tree,base)
        # A wider clearance between authored checkpoints reduces wall grazing
        # at racing speed. Use nominal capsule clearance for the narrow gates.
        roomy={p for p in terrain if all((p[0]+x,p[1]+y) in terrain for x,y in ((1,0),(-1,0),(0,1),(0,-1)))}
        current=survey_cell(*start)
        def travel(label,xy):
            nonlocal current
            dest=survey_cell(*xy)
            try: steps=path(current,dest,roomy)
            except ValueError: steps=path(current,dest,terrain)
            for step in steps[:-1]: positions.append((*world(step),""))
            positions.append((xy[0]-48,34-xy[1],label))
            current=dest
        if perch:
            travel("photo_position",(28.5,10.72) if seat=="upper" else (28.5,42))
        elif seat=="upper":
            travel("upper_J2_entry",(10.65,62.38))
            # Walk around the open shaft, then align to the upper portal's
            # centre before crossing the lintel rather than grazing its jamb.
            for x,y in ((8.25,62.38),(8.25,59.82),(6.38,59.82),(6.38,57.35)):
                positions.append((x-48,34-y,"upper_J2_turn"))
            current=survey_cell(6.38,57.35)
            for label,x,y in WINGS: travel(label,(x,y))
        else:
            for label,x,y,enter,leave in TOWERS:
                first=portal(x,y,enter,4.6)
                travel(label+"_approach",first)
                for level,point in (("inside",portal(x,y,enter,1.9)),("chamber",(x,y)),
                                    ("turn",portal(x,y,leave,1.9)),("outside",portal(x,y,leave,4.6))):
                    positions.append((point[0]-48,34-point[1],label+"_"+level))
                current=survey_cell(*portal(x,y,leave,4.6))
        routes[seat]=positions
    return routes


def fixture(perch=False):
    routes=route_data(perch)
    lines=["local wingRoute={}"]
    for seat,points in routes.items():
        lines.append("wingRoute."+seat+"={")
        lines.extend(f'    {{{x:.3f},{y:.3f},"{key}"}},' for x,y,key in points)
        lines.append("}")
    test="blacklights_perch.test" if perch else "blacklights_wings.test"
    return "\n".join(lines)+"\n"+(ROOT/"tools"/test).read_text()


def check_perch(logs):
    pattern=re.compile(r"BL_PERCH (authority|owner|proxy) (upper|lower) ([\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+)")
    reports=[]
    for process,role in (("server","authority"),("one","owner"),("two","proxy")):
        upper=[tuple(map(float,r[2:])) for r in pattern.findall(logs[process]) if r[:2]==(role,"upper")]
        floor=[r for r in upper if abs(r[1]+19.5)<.28 and abs(r[2]-23.28)<.28 and abs(r[3]-(DECK+.01))<.06]
        perch=[r for r in upper if abs(r[1]+19.5)<.35 and 21.65<r[2]<22.52 and abs(r[3]-(DECK+.63))<.065]
        if not floor or not perch or floor[-1][0]-floor[0][0]<1 or perch[-1][0]-perch[0][0]<1:
            raise ValueError(f"{process}: missing sustained contact with the floor or foothold")
        if max((r[3] for r in upper if floor[0][0]<r[0]<perch[-1][0]),default=0)<DECK+.97:
            raise ValueError(f"{process}: no observed jump onto the foothold")
        reports.append(f"{process} upper feet {floor[-1][3]:.3f} m on deck, {perch[-1][3]:.3f} m on foothold")
    for process,role in (("server","authority"),("one","proxy"),("two","owner")):
        lower=[tuple(map(float,r[2:])) for r in pattern.findall(logs[process]) if r[:2]==(role,"lower")]
        fixed=[r for r in lower if math.hypot(r[1]+19.5,r[2]+8)<.3 and abs(r[3])<.1]
        if not fixed or fixed[-1][0]-fixed[0][0]<2:
            raise ValueError(f"{process}: courtyard peer was absent from the sightline")
    return reports


def check(logs):
    pat=re.compile(r"BL_WING (authority|owner|proxy) (upper|lower) ([\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+)")
    reports=[]
    goals={"upper":[(x-48,34-y,key) for key,x,y in WINGS],"lower":[]}
    for tower,x,y,enter,leave in TOWERS:
        for key,xy in (("approach",portal(x,y,enter,4.6)),("inside",portal(x,y,enter,1.9)),("chamber",(x,y)),
                       ("turn",portal(x,y,leave,1.9)),("outside",portal(x,y,leave,4.6))):
            goals["lower"].append((xy[0]-48,34-xy[1],tower+"_"+key))
    for seat,points in goals.items():
        for process,role in (("server","authority"),("one","owner" if seat=="upper" else "proxy"),
                             ("two","proxy" if seat=="upper" else "owner")):
            samples=[tuple(map(float,r[2:])) for r in pat.findall(logs[process]) if r[:2]==(role,seat)]
            after=0
            for x,y,key in points:
                if not key: continue
                radius=.96 if key.endswith(("_inside","_turn")) else 1.1
                found=next((j for j in range(after,len(samples)) if
                    math.hypot(samples[j][1]-x,samples[j][2]-y)<radius
                    and abs(samples[j][3]-(DECK if seat=="upper" else 0))<.18),None)
                if found is None: raise ValueError(f"{process} {role} {seat}: missed {key}")
                after=found
            reports.append(f"{process} {role} {seat}: {sum(bool(p[2]) for p in points)} ordered checkpoints, {len(samples)} samples")
    return reports

