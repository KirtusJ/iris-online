-- Sample the server capsule at 16 Hz. Recent retracing can carry a brief
-- aiming opportunity, but cannot keep refreshing it by farming the same lane.
local Motion = {}
Motion.__index = Motion

function Motion.new()
    return setmetatable({trail={}, lastActive=-math.huge}, Motion)
end

function Motion:observe(tick, x, y, z, quiet)
    local trail = self.trail
    local prev = trail[#trail]
    if prev and tick == prev.tick then return end
    local dt = prev and (tick-prev.tick)/128 or 0
    local distance = prev and math.sqrt((x-prev.x)^2+(y-prev.y)^2) or 0
    -- A new epoch, delayed stream or discontinuity starts a new route.
    if prev and (dt <= 0 or dt > .25 or distance > 20*dt+.08 or math.abs(z-prev.z) > 26*dt+.1) then
        self.trail, self.lastActive = {}, -math.huge
        trail, prev, dt, distance = self.trail, nil, 0, 0
    end
    while trail[1] and tick-trail[1].tick > 640 do table.remove(trail, 1) end
    local fast = prev and not quiet and distance >= 3*dt
    local fresh = fast
    local seconds, travel, extent = 0, 0, 0
    for _, p in ipairs(trail) do
        local age = tick-p.tick
        local radius2 = (x-p.x)^2 + (y-p.y)^2
        if age >= 72 and radius2 < .9^2 and math.abs(z-p.z)<1.7 then fresh=false end
        if age < 224 then
            seconds, travel = seconds+p.seconds, travel+p.travel
            extent = math.max(extent,radius2)
        end
    end
    local s, d = fresh and dt or 0, fresh and distance or 0
    trail[#trail+1] = {tick=tick,x=x,y=y,z=z,seconds=s,travel=d}
    self.active = fresh and seconds+s >= 1.1 and travel+d >= 5 and extent >= 4^2 or false
    if self.active then self.lastActive=tick end
end

function Motion:canFlick(tick)
    return tick >= self.lastActive and tick-self.lastActive <= 40
end

return Motion

