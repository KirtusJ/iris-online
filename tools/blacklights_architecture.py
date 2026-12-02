"""Blacklights floor plans, in metres east/south from the outside NW corner.

Walkable corridors are the input to the construction. The solid complement
closes every unused bay. A path can enter another cross only at a named corner
or through a courtyard portal.
"""
import math

COURT = (21,75,13,55)
HALL_WIDTH = 3.20
HOP_HEADROOM = 3.45
TOWER_RADIUS = 4.10
BOUNDS = (1,95,1,67)
TOWERS = (("J1",6,6,("east","south")),("J2",6,62,("east","north")),
          ("J3",90,62,("west","north")))
SPIRAL = (84,94,1,12)
NW_STAIR = (12,15,15,18)
CAT_STAIR = (51,54,60,63)
# Two designated court mouths per lower cross. The intervening foundations run
# to the underside of the upper deck, including above each doorway lintel.
PORTALS={"north":((31.9,35.1),(58.9,62.1)), "south":((32.9,36.1),(58.9,62.1)),
         "west":((23.9,27.1),(40.9,44.1)), "east":((22.9,26.1),(39.9,43.1))}

# Upper rim intervals, in metres along each side. Ordinary panels stand 2.85 m
# above the deck. Essential transit openings are just wide enough for the route.
# At the two viewing stations the wall drops only to a high sill.
RIM={
    "north":[(27.1,29.9,"perch"),(32.65,34.35,"climb"),(57.70,61.00,"bridge")],
    "south":[(57.70,61.00,"bridge"),(67.12,68.88,"climb")],
    "west":[(20.35,23.65,"ramp"),(32.35,35.65,"launch"),(41.65,43.35,"climb")],
    "east":[(20.35,23.65,"ramp"),(32.35,35.65,"landing"),(37.0,39.6,"perch"),(40.65,42.35,"climb")],
}

# Each upper side is one ordinary hallway. Short spurs are for the bridges,
# vertical connections and the two opposite ledges.
UPPER={
    "north":[(6,6.38),(22,6.38),(22,9.55),(42,9.55),(42,5),(65,5),(65,8),(89,8)],
    "east":[(89,7),(89,18),(84,18),(84,29),(78.65,29),(78.65,42),(83.5,42),(83.5,53),(90.38,53),(90.38,62)],
    "south":[(6,62.38),(20,62.38),(20,58.6),(40,58.6),(40,63),(61,63),(61,58.6),(77,58.6),(77,61.62),(90,61.62)],
    "west":[(5.62,6),(5.62,19),(10,19),(10,29),(17.35,29),(17.35,39),(8,39),(8,51),(6.38,51),(6.38,62)],
}
UPPER_SPURS=[
    [(59.3,5),(59.3,14)],[(59.3,63),(59.3,54)],
    [(10,19),(13.5,19),(13.5,13)],[(52.5,63),(52.5,59)],
    [(10,21),(18.5,21),(18.5,23)],[(84,22),(76,22)],
    [(18,34),(21,34)],[(78,34),(75,34)],
    [(44,63),(44,57)],[(33.5,9.55),(33.5,13)],
    [(68,58.6),(68,54)],[(8,43),(21,43)],[(83.5,43),(75,43)]
]
# Main corridors and bypasses share junctions within a cross. The four sectors
# have distinct room shapes and a choice of approaches to each court opening.
LOWER={
    "north":[(6,6.38),(25,6.38),(25,4.6),(47,4.6),(47,7.0),(68,7),(68,4.6),(89,4.6)],
    "east":[(89,7),(89,18),(91.5,18),(91.5,33),(87,33),(87,49),(90.38,49),(90.38,62)],
    "south":[(6,62.38),(22,62.38),(22,64),(40,64),(40,61.7),(62,61.7),(62,64.2),(79,64.2),(79,61.62),(90,61.62)],
    "west":[(5.62,6),(5.62,23),(8.4,23),(8.4,37),(4.8,37),(4.8,52),(6.38,52),(6.38,62)]
}
BYPASSES=[
    [(17,6.38),(17,10.4),(33.5,10.4),(33.5,4.6)],
    [(33.5,10.4),(48.5,10.4),(48.5,7)],
    [(53,7),(53,3.4),(61,3.4),(61,10.5),(76,10.5),(76,4.6)],
    [(89,15),(80,15),(80,25),(85,25),(85,30),(91.5,30)],
    [(91.5,21),(87,21),(87,26),(85,26)],
    [(87,37),(80,37),(80,45),(85,45),(85,52),(90.38,52)],
    [(87,45),(92,45),(92,55),(90.38,55)],
    [(18,62.38),(18,57.6),(34.5,57.6),(34.5,64)],
    [(34.5,57.6),(45,57.6),(45,61.7)],
    [(43,61.7),(43,65),(55.5,65),(55.5,61.7)],
    [(60.5,61.7),(60.5,57.6),(71,57.6),(71,64.2)],
    [(71,57.6),(78,57.6),(78,61.62)],
    [(5.62,16),(13.5,16),(13.5,22),(17.5,22),(17.5,30),(8.4,30)],
    [(8.4,27),(12.4,27),(12.4,33),(8.4,33)],
    [(4.8,40),(13,40),(13,45),(17.4,45),(17.4,51),(6.38,51)],
    [(6.38,55),(11,55),(11,48),(13,48)]
]
LOWER_MOUTHS=[
    [(33.5,10.4),(33.5,14)],[(60.5,10.5),(60.5,14)],
    [(80,24.5),(74,24.5)],[(80,41.5),(74,41.5)],
    [(34.5,57.6),(34.5,54)],[(60.5,57.6),(60.5,54)],
    [(17.5,25.5),(22,25.5)],[(13,42.5),(22,42.5)],
    [(52.5,61.7),(52.5,58.8)],[(13.5,16),(13.5,13)]
]


def ribbon(points,width):
    r=width/2
    for (a,b),(c,d) in zip(points,points[1:]):
        if a!=c and b!=d:
            raise ValueError(f"diagonal plan segment {(a,b),(c,d)}")
        yield (min(a,c)-r,max(a,c)+r,min(b,d)-r,max(b,d)+r)


def complement(holes,bounds=BOUNDS):
    """Rectangular decomposition of the space outside a union of rectangles."""
    x0,x1,y0,y1=bounds
    clipped=[(max(a,x0),min(b,x1),max(c,y0),min(d,y1)) for a,b,c,d in holes
             if a<x1 and b>x0 and c<y1 and d>y0]
    ys=sorted({y0,y1,*(v for _,_,a,b in clipped for v in (a,b))})
    open_spans={}
    for low,high in zip(ys,ys[1:]):
        cuts=sorted((a,b) for a,b,c,d in clipped if c<high and d>low)
        free=[]
        left=x0
        for a,b in cuts+[(x1,x1)]:
            if left<a-.00001: free.append((left,a))
            left=max(left,b)
        for span in list(open_spans):
            if span not in free: yield (*span,open_spans.pop(span),low)
        for span in free: open_spans.setdefault(span,low)
    for span,start in open_spans.items(): yield (*span,start,y1)


def reserved(upper):
    rooms=[COURT,SPIRAL,NW_STAIR,CAT_STAIR]
    reach=TOWER_RADIUS+.19
    rooms.extend((x-reach,x+reach,y-reach,y+reach) for _,x,y,_ in TOWERS)
    if upper:
        rooms.extend([(14.5,21.2,30.8,37.2),(74.8,81.5,30.8,37.2),
                      (15.3,21,19.5,24.5),(75,80,19.5,24.5),(41,47,55,59),
                      (25,32,7.8,12.7),(75,80.6,35.5,40.9)])
    else:
        rooms.append((39,54,59,63.4))
    for side,points in (UPPER if upper else LOWER).items():
        rooms.extend(ribbon(points,(3.8 if side in ("east","west") else 4.0) if upper else 3.50))
    for points in (UPPER_SPURS if upper else BYPASSES+LOWER_MOUTHS):
        rooms.extend(ribbon(points,HALL_WIDTH))
    return rooms


def upper_rim(level):
    # A player may still drop from the open bridge. Route mouths and local
    # climbs pierce the rim; their cheeks narrow the oblique views from the hall.
    for side,intervals in RIM.items():
        horizontal=side in ("north","south")
        lo,hi=(21,75) if horizontal else (13,55)
        edge={"north":13,"south":55,"west":21,"east":75}[side]
        outward=-1 if side in ("north","west") else 1
        def rim_box(tag,a,b,d0,d1,z0,z1,mat):
            p,q=sorted((edge+outward*d0,edge+outward*d1))
            span=(a,b,p,q) if horizontal else (p,q,a,b)
            level.rect(side+" rim "+tag,*span,z0,z1,mat)
        def panel(a,b,index):
            if b<=a: return
            rim_box(f"screen {index}",a,b,-.02,.42,5,7.85,"blacklights_wall")
        prev=lo
        for i,(a,b,kind) in enumerate(intervals):
            panel(prev,a,i)
            if kind=="perch":
                rim_box("high sill",a,b,-.02,.42,5,6.91,"ink")
                rim_box("perch coping",a,b,-.045,.445,6.88,6.93,"slate")
                # A deliberate jump onto the 0.62-m foothold lifts the eye to
                # 2.22 m. Full-height cheeks shield both sides of this short bay.
                rim_box("foothold",a+.32,b-.32,.43,1.39,5,5.62,"blacklights_deck")
                rim_box("left cheek",a-.19,a+.03,.42,1.53,5,7.85,"blacklights_wall")
                rim_box("right cheek",b-.03,b+.19,.42,1.53,5,7.85,"blacklights_wall")
            else:
                length=.75 if kind=="climb" else 1.35
                rim_box(kind+" left return",a-.22,a,-.015,length,5,7.7,"blacklights_wall")
                rim_box(kind+" right return",b,b+.22,-.015,length,5,7.7,"blacklights_wall")
            prev=b
        panel(prev,hi,len(intervals))


def shaft_center(x,y,doors):
    # Keep the drop in the blind corner and a continuous landing between the doors.
    return x+(-1.15 if "east" in doors else 1.15), y+(-1.15 if "south" in doors else 1.15)


def build(level):
    rect,box=level.rect,level.box
    rect("Labyrinth foundation",0,96,0,68,-.55,0,"blacklights_lower")
    rect("Upper darkness",0,96,0,68,13.5,13.75,"graphite")
    for name,span in (("north",(0,96,0,1)),("south",(0,96,67,68)),
                      ("west",(0,1,1,67)),("east",(95,96,1,67))):
        rect(name+" perimeter",*span,0,13.5,"graphite")
    notches=[(31.8,35.2,11.6,13),(75,76.4,39.8,43),(66.6,69.4,55,56.5),(19.6,21,41,44)]
    shafts=[]
    for _,x,y,doors in TOWERS:
        cx,cy=shaft_center(x,y,doors)
        shafts.append((cx-1.45,cx+1.45,cy-1.45,cy+1.45))
    spiral_opening=(85.8,92.45,2.75,10.25)
    for i,span in enumerate(complement([COURT,spiral_opening,NW_STAIR,CAT_STAIR,*notches,*shafts])):
        rect(f"Overgrid deck {i+1:03}",*span,4.70,5,"blacklights_deck")
    upper_rim(level)
    for upper,prefix,base,top in ((False,"Labyrinth",0,4.70),(True,"Overgrid",5,8.08)):
        for i,span in enumerate(complement(reserved(upper))):
            rect(f"{prefix} sealed bay {i+1:03}",*span,base,top,"blacklights_wall")
    # The strict inner foundation spans interrupted by flush, low doorways.
    for side,gaps in PORTALS.items():
        horizontal=side in ("north","south")
        lo,hi=(21,75) if horizontal else (13,55)
        at={"north":13,"south":55,"west":21,"east":75}[side]
        def face(label,a,b,bottom,top):
            span=(a,b,at-.28,at+.28) if horizontal else (at-.28,at+.28,a,b)
            rect(side+" foundation "+label,*span,bottom,top,"ink")
        current=lo
        for i,(a,b) in enumerate(gaps,1):
            face("wall "+str(i),current,a,0,4.7)
            face("portal "+str(i),a,b,HOP_HEADROOM,4.7)
            current=b
        face("end wall",current,hi,0,4.7)
    # Four local baffle groups keep a large central clearing under the skyline.
    for sx in (-1,1):
        for sy in (-1,1):
            pts=[(48+sx*22,34+sy*16),(48+sx*12,34+sy*16),
                 (48+sx*12,34+sy*9),(48+sx*7,34+sy*9)]
            for j,span in enumerate(ribbon(pts,.45)):
                rect(f"Courtyard elbow {sx} {sy} {j}",*span,0,2.30,"blacklights_wall")
            box(f"Court return {sx} {sy}",48+sx*12,34+sy*3.4,1.12,.48,3.7,2.24,"blacklights_wall")
    rect("Open bridge",57.75,60.95,13,55,4.70,5,"ink")
    for x in (57.83,60.87):
        rect(f"Bridge edge {x}",x-.025,x+.025,13,55,5.001,5.009,"ice",solid=False)
    rect("High bridge",31,65,20.4,23.6,8.70,9,"slate")
    for y in (20.32,23.68):
        box(f"High sill {y}",48,y,9.73,34,.16,1.46,"ink")
        box(f"High header {y}",48,y,12.39,34,.16,.26,"graphite")
        for x in (31.1,37,43,49,55,61,64.9):
            box(f"High aperture {x} {y}",x,y,11.36,.085,.16,1.80,"ink")
    rect("Bridge canopy",31,65,20.24,23.76,9+HOP_HEADROOM,9+HOP_HEADROOM+.22,"graphite")
    theta=math.atan2(4,12)
    for side,x,sign in (("West",25,-1),("East",71,1)):
        box(side+" bridge approach",x-sign*.12*math.sin(theta),22,7-.12*math.cos(theta),
            math.hypot(12,4),HALL_WIDTH,.24,"slate",[0,sign*math.degrees(theta),0])
    level.switchback("Northwest stairs",12,15,3)
    level.switchback("Catwalk stairs",51,60,3)
    for i in range(29):
        t=i*1.75*math.pi/28
        box(f"Spiral tread {i+1:02}",89+3.1*math.cos(t),6.5+3.1*math.sin(t),5*(i+1)/29-.11,
            1.65,.82,.22,"slate" if i%4==0 else "blacklights_deck",[0,0,-math.degrees(t)])
    rect("Spiral exit",90.5,94.1,1,4.49,4.76,5,"blacklights_deck")
    for label,x,y,doors in TOWERS: level.tower(label,x,y,doors)
    for i in range(5):
        box(f"North ascent ledge {i+1}",33.5+(.58 if i%2 else -.58),16.35-i*.9,.62+i*.87,
            1.48,.9,.24,"slate")
    slope=math.atan2(3.75,5.7)
    box("South inclined foundation",68,51.5,1.77,1.7,math.hypot(3.75,5.7),.28,"ink",[-math.degrees(slope),0,0])
    box("South catch",68,55.25,4.4,1.75,1.05,.22,"slate")
    box("East grapple shelf",75.4,41.5,3.95,1.36,1.85,.24,"slate")
    box("West underledge transfer",20.7,42.4,3.5,1.22,1.6,.26,"slate")
    rect("Catwalk soffit",39.4,50.9,59.1,63.4,HOP_HEADROOM,HOP_HEADROOM+.22,"graphite")
    for name,x,y,z,mat in (("Gate threshold",48,34,0,"violet"),("Gate return",44,57.5,5,"violet"),
                           ("Faith plate",18.6,34,5,"ice"),("Leap receiver",77.4,34,5,"ice"),
                           ("Catwalk Band",50,61.4,0,"signal")):
        box(name,x,y,z+.012,1.55,1.55,.024,mat,[0,0,45],False)
    for side,gaps in PORTALS.items():
        for i,(a,b) in enumerate(gaps):
            if side in ("north","south"):
                x,y=(a+b)/2,(13 if side=="north" else 55);size=(b-a-.3,.59,.035)
            else:
                x,y=(21 if side=="west" else 75),(a+b)/2;size=(.59,b-a-.3,.035)
            box(f"{side} UV portal {i}",x,y,HOP_HEADROOM-.015,*size,"blacklights_uv",solid=False)
    # Pairs of marks identify a receiving edge before the player reaches it.
    for side,xc,yc,dx,dy in (("north",28.5,11.4,0,1),("east",76.6,38.3,-1,0)):
        for i in range(2):
            box(f"{side} perch tread {i+1}",xc-dx*(.45+.70*i),yc-dy*(.45+.70*i),5.014,
                .78 if dx==0 else .070,.070 if dx==0 else .78,.012,"slate",solid=False)
    for y in (13,55):
        side=1 if y==13 else -1
        for i in range(3):
            for x in (58.0,60.7):
                box(f"Bridge threshold {x} {y} {i}",x,y-side*(.80+i*1.15),5.011,.085,.50,.012,"ice",solid=False)
    for side,gaps in PORTALS.items():
        horizontal=side in ("north","south")
        normal=-1 if side in ("north","west") else 1
        edge={"north":13,"south":55,"west":21,"east":75}[side]
        for i,(a,b) in enumerate(gaps):
            for j,t in enumerate((a+.26,b-.26)):
                xy=(t,edge+normal*.72) if horizontal else (edge+normal*.72,t)
                box(f"{side} portal threshold {i} {j}",*xy,.012,
                    .10 if horizontal else .94,.94 if horizontal else .10,.014,"ice",solid=False)
    # Foreground rhythm on the long runs; light stays local at decision points.
    for upper,paths in ((True,UPPER),(False,LOWER)):
        for side,points in paths.items():
            for i in range(2,len(points)-1,2):
                x,y=points[i]
                for j,(tx,ty) in enumerate((points[i-1],points[i+1])):
                    length=math.hypot(tx-x,ty-y)
                    dx,dy=(tx-x)/length,(ty-y)/length
                    extent=min(1.16,length*.47)
                    box(f"{side} {'upper' if upper else 'lower'} bend {i} {j}",
                        x+dx*extent/2,y+dy*extent/2,5.014 if upper else .014,
                        extent if dx else .10,extent if dy else .10,.014,
                        "cobalt" if upper else "slate",solid=False)

