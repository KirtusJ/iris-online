-- One presentation rig per court. Only the locally controlled participant moves it.
local Body = {}
Body.__index = Body

local function child(parent, name)
    local children = TransformBus.Event.GetChildren(parent)
    for i = 1, #children do
        if GameEntityContextRequestBus.Broadcast.GetEntityName(children[i]) == name then return children[i] end
    end
end

function Body.new(camera)
    local level = TransformBus.Event.GetParentId(camera)
    local root = child(level, "Iris body")
    if not root then return end
    local legs = {}
    for i, side in ipairs({"Left", "Right"}) do
        local hip = child(root, side .. " hip")
        local knee = hip and child(hip, side .. " knee")
        if not knee then return end
        legs[i] = {hip=hip, knee=knee, side=i*2-3}
    end
    return setmetatable({root=root, legs=legs, rest=TransformBus.Event.GetWorldTM(root),
        stride=0, swing=0, tuck=0}, Body)
end

function Body:Step(p, yaw, ground, dt)
    TransformBus.Event.SetWorldTranslation(self.root, p)
    TransformBus.Event.SetWorldRotationQuaternion(self.root, Quaternion.CreateRotationZ(yaw))
    local dp = p - (self.last or p)
    self.last = p
    local distance = math.sqrt(dp.x*dp.x + dp.y*dp.y)
    if dt <= 0 or dt > 0.2 or distance > 16 * dt then
        self.stride, self.swing, self.tuck = 0, 0, ground and 0 or 1
        distance = 0
    end
    local blend = 1 - math.exp(-14 * dt)
    local drive = ground and math.min(1, distance / math.max(0.001, 4 * dt)) or 0
    self.swing = self.swing + (drive - self.swing) * blend
    self.tuck = self.tuck + ((ground and 0 or 1) - self.tuck) * blend
    if ground and distance > 0.0001 then
        self.stride = (self.stride + distance * 2 * math.pi / 2.5) % (2 * math.pi)
        self.forward = (dp.y * math.cos(yaw) - dp.x * math.sin(yaw)) / distance
        self.lateral = (dp.x * math.cos(yaw) + dp.y * math.sin(yaw)) / distance
    end

    for _, leg in ipairs(self.legs) do
        local phase = math.sin(self.stride) * leg.side
        local step = self.swing * phase
        local hip = step * (self.forward or 0) * 0.44 + self.tuck * (0.48 + leg.side * 0.10)
        local knee = -math.max(0, step) * 0.55 - self.tuck * 0.82
        local outward = -step * (self.lateral or 0) * 0.22
        TransformBus.Event.SetLocalRotationQuaternion(leg.hip, Quaternion.CreateRotationY(outward) * Quaternion.CreateRotationX(hip))
        TransformBus.Event.SetLocalRotationQuaternion(leg.knee, Quaternion.CreateRotationX(knee))
    end
end

function Body:Release()
    TransformBus.Event.SetWorldTM(self.root, self.rest)
end

return Body
