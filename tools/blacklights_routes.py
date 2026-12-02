"""Check the physical route in all six Blacklights tracks from a packaged run."""
import re

ROW = re.compile(r"BL_ROUTE (authority|owner|proxy) (upper|lower) ([\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+) (\d+)")


def check(logs):
    result = []
    survey = {label:(float(z),name.strip()) for label,z,name in
              re.findall(r"BL_SURVEY (\w+) ([-\d.]+) ([^\r\n]+)",logs["server"])}
    for label,z,prefix in (("deck",5,"Overgrid deck"),("court",0,"Labyrinth foundation"),
                          ("open",5,"Open bridge"),("high",9,"High bridge"),
                          ("west_ramp",7,"West bridge approach"),("east_ramp",7,"East bridge approach"),
                          *((label,0,"Labyrinth foundation") for label in ("J1","J2","J3","spiral_base"))):
        actual,name=survey.get(label,(float("inf"),"missing"))
        if abs(actual-z)>.03 or not name.startswith(prefix):
            raise ValueError(f"PhysX survey {label}: {actual} m, {name}, expected {z} m on {prefix}")
    result.append(f"{len(survey)} native PhysX surface probes matched")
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
                require(any(y< -12 and abs(z-5)<.15 for _,x,y,z,s in track),"missing deck departure")
                bridge = [r for r in track if 0<r[2]<6.8 and 5.9<r[1]<7.1 and abs(r[3]-5)<.15]
                require(any(r[4]==1 for r in bridge),"no eligible movement on open bridge")
                require(any(r[4]==0 and r[2]>5 for r in bridge),"bridge stop did not expire")
                require(any(.4<r[3]<4.6 and r[1]<5.4 for r in track),"no observed free drop")
                require(any(r[3]<.15 and r[1]>5 for r in track),"missing lower-floor return")
            else:
                shuttle = [r for r in track if abs(r[2]+8)<.2]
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

