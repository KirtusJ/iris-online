-- The first-person body supplies the grounded stride for the equipment and legs.
local RailPose = {}
RailPose.__index = RailPose

function RailPose.new()
    return setmetatable({ kick=0, settle=0 }, RailPose)
end

function RailPose:Fire()
    self.kick = 0.036
end

function RailPose:Step(body, grounded, dt)
    if dt <= 0 or dt > 0.2 then
        self.settle, self.kick = 0, 0
        self.grounded = grounded
        return Vector3(0,0,0)
    end
    local phase = body and body.stride or 0
    local weight = body and body.swing or 0
    if grounded and self.grounded == false then self.settle = 0.009 end
    self.grounded = grounded
    local x = 0.006*math.sin(phase)*weight
    local z = 0.004*math.cos(2*phase)*weight - self.settle
    local offset = Vector3(x, -self.kick, z)
    self.settle = self.settle*math.exp(-13*dt)
    self.kick = self.kick*math.exp(-18*dt)
    return offset
end

return RailPose
