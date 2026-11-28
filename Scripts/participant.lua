local Participant = { Properties = {} }

function Participant:OnActivate()
    self.elapsed = 0
    self.sample = 0
    self.tick = TickBus.Connect(self)
end

function Participant:OnTick(dt)
    self.elapsed = self.elapsed + dt
    if self.elapsed < 0.25 then return end
    if not self.role then
        self.role = "proxy"
        if NetBindComponent.IsNetEntityRoleAuthority(self.entityId) then self.role = "authority"
        elseif NetBindComponent.IsNetEntityRoleAutonomous(self.entityId) then self.role = "owner" end
        Debug.Log("CourtSession joined " .. self.role .. " " .. tostring(self.entityId))
    end
    if self.sample < 3 and self.elapsed >= 1 + self.sample * 3 then
        local p = TransformBus.Event.GetWorldTranslation(self.entityId)
        Debug.Log(string.format("CourtSession sample %s %s %.2f %.2f %.2f", self.role, tostring(self.entityId), p.x, p.y, p.z))
        self.sample = self.sample + 1
    end
end

function Participant:OnDeactivate()
    self.tick:Disconnect()
    if self.role then Debug.Log("CourtSession left " .. self.role .. " " .. tostring(self.entityId)) end
end

return Participant
