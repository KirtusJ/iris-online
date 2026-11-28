local Participant = { Properties = {} }

function Participant:OnActivate()
    self.forward, self.back, self.left, self.right = 0, 0, 0, 0
    self.steer, self.jump = 0, 0
    self.yaw, self.pitch, self.steerYaw = 0, 0, 0
    self.brake = false
    self.listeners = {}
    self.network = CourtInputComponentBusHandler.Connect(self, self.entityId)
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
        if self.role == "owner" then self:BindControls() end
        Debug.Log("CourtSession joined " .. self.role .. " " .. tostring(self.entityId))
    end
    if self.role == "owner" then
        local camera = CameraSystemRequestBus.Broadcast.GetActiveCamera()
        if camera and camera:IsValid() then
            local position = TransformBus.Event.GetWorldTranslation(self.entityId)
            TransformBus.Event.SetWorldTranslation(camera, position + Vector3(0,0,1.6))
            TransformBus.Event.SetWorldRotationQuaternion(camera, Quaternion.CreateRotationZ(self.yaw) * Quaternion.CreateRotationX(self.pitch))
        end
    end
    if self.sample < 3 and self.elapsed >= 1 + self.sample * 3 then
        local p = TransformBus.Event.GetWorldTranslation(self.entityId)
        Debug.Log(string.format("CourtSession sample %s %s %.2f %.2f %.2f", self.role, tostring(self.entityId), p.x, p.y, p.z))
        self.sample = self.sample + 1
    end
end

function Participant:Bind(name, pressed, released, held)
    local listener = { OnPressed = pressed, OnReleased = released, OnHeld = held }
    listener.connection = InputEventNotificationBus.Connect(listener, InputEventNotificationId(name))
    table.insert(self.listeners,listener)
end

function Participant:BindControls()
    for _, name in ipairs({"Forward", "Back", "Left", "Right"}) do
        local key = string.lower(name)
        self:Bind(name, function()
            if self[key] == 0 then
                self[key] = 1
                self.steer = (self.steer + 1) % 256
                self.steerYaw = self.yaw
            end
        end, function() self[key] = 0 end)
    end
    local horizontal = function(_, dx) self.yaw = math.atan2(math.sin(self.yaw-dx*0.0025), math.cos(self.yaw-dx*0.0025)) end
    local vertical = function(_, dy) self.pitch = math.max(-1.45,math.min(1.45,self.pitch-dy*0.0025)) end
    self:Bind("MouseX", horizontal, nil, horizontal)
    self:Bind("MouseY", vertical, nil, vertical)
    self:Bind("Jump", function() self.jump = (self.jump + 1) % 256 end)
    self:Bind("Brake", function() self.brake = true end, function() self.brake = false end)
end

function Participant:CreateInput()
    return CourtInputComponentNetworkInput.CreateFromValues(self.forward-self.back, self.right-self.left,
        self.yaw, self.steerYaw, self.steer, self.jump, self.brake)
end

function Participant:ProcessInput(command, dt)
    local id = self.entityId
    local state = CourtInputComponent
    local v = state.GetVelocity(id)
    local forward = math.max(-1,math.min(1,command:GetForward()))
    local right = math.max(-1,math.min(1,command:GetRight()))
    local freshSteer = command:GetSteerSequence() ~= state.GetLastSteer(id)
    local freshJump = command:GetJumpSequence() ~= state.GetLastJump(id)
    state.SetLastSteer(id,command:GetSteerSequence())
    state.SetLastJump(id,command:GetJumpSequence())
    local grounded = CharacterGameplayRequestBus.Event.IsOnGround(id) and v.z <= 0
    local steering = state.GetSteering(id)
    local heading = state.GetHeading(id)
    if freshSteer then heading=command:GetSteerYaw(); steering=true end
    local brake=command:GetBrake()
    if grounded or brake or (forward==0 and right==0) then steering=false end
    state.SetHeading(id,heading)
    state.SetSteering(id,steering)
    local yaw = grounded and command:GetYaw() or heading
    local scale = 5 / math.max(1,math.sqrt(forward*forward+right*right))
    local targetX=(right*math.cos(yaw)-forward*math.sin(yaw))*scale
    local targetY=(forward*math.cos(yaw)+right*math.sin(yaw))*scale
    local x,y,z=v.x,v.y,v.z
    if grounded then
        x,y,z=targetX,targetY,freshJump and 5.6 or 0
    else
        z=z-13*dt
        if brake or steering then
            if brake then targetX,targetY=0,0 end
            local dx,dy=targetX-x,targetY-y
            local distance=math.sqrt(dx*dx+dy*dy)
            local step=(brake and 18 or 10)*dt
            if distance<=step then x,y=targetX,targetY
            else x,y=x+dx*step/distance,y+dy*step/distance end
        end
    end
    local velocity=Vector3(x,y,z)
    state.SetVelocity(id,velocity)
    NetworkCharacterRequestBus.Event.TryMoveWithVelocity(id,velocity,dt)
end

function Participant:OnDeactivate()
    self.tick:Disconnect()
    self.network:Disconnect()
    for _, listener in ipairs(self.listeners) do listener.connection:Disconnect() end
    if self.role then Debug.Log("CourtSession left " .. self.role .. " " .. tostring(self.entityId)) end
end

return Participant
