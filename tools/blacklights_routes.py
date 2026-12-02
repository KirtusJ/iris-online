"""Check the physical route in all six Blacklights tracks from a packaged run."""
import re
from blacklights_architecture import DECK, HIGH_BRIDGE

ROW = re.compile(r"BL_ROUTE (authority|owner|proxy) (upper|lower) ([\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+) (\d+)")


def check(logs):
    result = []
    survey = {label:(float(z),name.strip()) for label,z,name in
              re.findall(r"BL_SURVEY (\w+) ([-\d.]+) ([^\r\n]+)",logs["server"])}
    for label,z,prefix in (("deck",DECK,"Overgrid deck"),("court",0,"Labyrinth foundation"),
                          ("open",DECK,"Open bridge"),("high",HIGH_BRIDGE,"High bridge"),
                          ("west_ramp",DECK+2,"West bridge approach"),("east_ramp",DECK+2,"East bridge approach"),
                          *((label,0,"Labyrinth foundation") for label in ("J1","J2","J3","spiral_base"))):
        actual,name=survey.get(label,(float("inf"),"missing"))
        if abs(actual-z)>.03 or not name.startswith(prefix):
            raise ValueError(f"PhysX survey {label}: {actual} m, {name}, expected {z} m on {prefix}")
    result.append(f"{len(survey)} native PhysX surface probes matched")
    doors=re.findall(r"BL_DOOR (J\d) (\w+) (\[[^\r\n]+)",logs["server"])
    expected={("J1","east"),("J1","south"),("J2","east"),("J2","north"),("J3","west"),("J3","north")}
    if {(tower,side) for tower,side,_ in doors}!=expected:
        raise ValueError("Missing tower doorway survey")
    for tower,side,line in doors:
        hits=re.findall(r"\[([^\]]*)\]",line)
        if hits!=["-","-","-",f"{tower} lower jamb A {side}",f"{tower} lower jamb B {side}",
                  f"{tower} lower lintel {side}"]:
            raise ValueError(f"{tower} {side} opening: {hits}")
    result.append("Six tower doorways admitted three interior rays; both jambs and each lintel stopped the exterior rays")
    shots=dict(re.findall(r"BL_SIGHT (\w+) \[([^\]]+)\]",logs["server"]))
    for side in ("north","east"):
        for condition in ("normal","approach"):
            if shots.get(side+"_"+condition)!=side+" rim high sill":
                raise ValueError(f"{side} viewing bay leaked a standing sightline: {shots}")
        if shots.get(side+"_perched")!="clear":
            raise ValueError(f"{side} perched eye could not see its surveyed courtyard target: {shots}")
    if not shots.get("ordinary_screen","").startswith("north rim screen"):
        raise ValueError(f"full-height rim leaked a raised-eye sightline: {shots}")
    result.append("Both high sills blocked standing eyes and admitted perched eyes; the full-height control blocked the raised eye")
    m=re.search(r"BL_RIM stations=(\d+) standing=(\d+) elevated=(\d+)",logs["server"])
    if m is None: raise ValueError("missing full-rim survey")
    count,standing,elevated=map(int,m.groups())
    if count!=768 or not (.84<=standing/count<=.90 and 17<=standing-elevated<=25):
        raise ValueError(f"unexpected full-rim eye-height coverage: {m.groups()}")
    result.append(f"Native rim blocked {standing}/{count} standing-eye probes ({standing/count:.1%}); {elevated}/{count} elevated")
    for seat, owner, other in (("upper","one","two"), ("lower","two","one")):
        for process, role in (("server","authority"),(owner,"owner"),(other,"proxy")):
            log = logs[process]
            if "[Error] (Script)" in log:
                raise ValueError(f"script error in {process}")
            track = [tuple(map(float, row[2:])) for row in ROW.findall(log)
                     if row[:2] == (role,seat)]
            def require(condition, message):
                if not condition:
                    raise ValueError(f"{process} {role} {seat}: {message}")
            require(len(track)>30,"too few observations")
            if seat=="upper":
                require(any(y< -20 and abs(z-DECK)<.15 for _,x,y,z,s in track),"missing deck departure")
                bridge = [r for r in track if 0<r[2]<6.8 and 10.7<r[1]<12 and abs(r[3]-DECK)<.15]
                require(any(r[4]==1 for r in bridge),"no eligible movement on open bridge")
                require(any(r[4]==0 and r[2]>5 for r in bridge),"bridge stop did not expire")
                require(any(.4<r[3]<4.6 and r[1]<10.1 for r in track),"no observed free drop")
                require(any(r[3]<.15 and r[1]>9.7 for r in track),"missing lower-floor return")
            else:
                shuttle = [r for r in track if abs(r[2]+12)<.2]
                require(len(shuttle)>15 and max(r[1] for r in shuttle)-min(r[1] for r in shuttle)>4.2,
                        "shuttle did not traverse its lane")
                require(all(r[4]==0 for r in shuttle),"local shuttle renewed permission")
                reversals=[]
                for _,x,y,z,s in shuttle:
                    side = 1 if x>-.9 else -1 if x< -5.1 else 0
                    if side and (not reversals or reversals[-1]!=side): reversals.append(side)
                require(len(reversals)>=5,"insufficient opposite endpoints")
                require(any(y>4 and z<.15 and s==1 for _,x,y,z,s in track),"no eligible courtyard rotation")
            result.append(f"{process} {role} {seat}: {len(track)} samples")
    return result

