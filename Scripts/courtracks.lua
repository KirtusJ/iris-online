-- Each player replicates the rack they emptied. Removing that player restocks
-- the rack. The server reserves it immediately in the same physics step.
local Racks = {}
local claims = {}
local stations = {
    {name="West railgun display", x=-3.12, y=-7.08},
    {name="East railgun display", x=3.12, y=-7.08},
}

function Racks.SetClaim(id, slot)
    claims[tostring(id)] = slot ~= 0 and slot or nil
end

local function occupied(slot)
    for _, claim in pairs(claims) do
        if claim == slot then return true end
    end
    return false
end

function Racks.InReach(p, yaw)
    if math.abs(p.z) > 0.65 then return nil end
    for i, s in ipairs(stations) do
        local x,y = s.x-p.x, s.y-p.y
        local dist = math.sqrt(x*x+y*y)
        if dist <= 1.85 and (dist < 0.10 or y*math.cos(yaw)-x*math.sin(yaw) >= 0.20*dist)
            and not occupied(i) then return i end
    end
end

local function child(parent, name)
    local children = TransformBus.Event.GetChildren(parent)
    for i = 1, #children do
        if GameEntityContextRequestBus.Broadcast.GetEntityName(children[i]) == name then return children[i] end
    end
end

function Racks.NewView(camera)
    local level = TransformBus.Event.GetParentId(camera)
    local view = {}
    for i, s in ipairs(stations) do
        local display = child(level, s.name)
        if not display then return nil end
        view[i] = {parts=TransformBus.Event.GetChildren(display)}
        if #view[i].parts == 0 then return nil end
    end
    return view
end

function Racks.UpdateView(view)
    for i, display in ipairs(view) do
        local available = not occupied(i)
        if display.available ~= available then
            for j = 1, #display.parts do
                RenderMeshComponentRequestBus.Event.SetVisibility(display.parts[j], available)
            end
            display.available = available
        end
    end
end

return Racks
