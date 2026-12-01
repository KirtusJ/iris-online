local Participant = { Properties = {} }
local runSpeed, maxRunSpeed, runAcceleration = 7.5, 10.5, 3.5
local runningJumpGain, maxCarrySpeed = 1.5, 12

-- Keep camera-relative equipment inside the capsule at contact. Scaling every
-- offset about the eye preserves its projected outline, including bob and kick.
local equipmentScale = 0.27

-- Placeholder values for the first authoritative damage interaction. Health,
-- damage and what a hit means are open design decisions; nothing happens at 0.
-- Initial health (100) is the Health property's Init in CourtInputComponent.
local placeholderLineDamage, lineRange = 25, 45

-- Resolve a heavy line on the server: the nearest surface along the ray, static
-- or another participant's capsule. The shooter's own capsule is skipped (the eye
-- is inside it). Returns the end point and, if a participant was hit first, it.
local function traceLine(shooter, eye, aim)
    local physics = GetPhysicsSystem()
    local scene = physics and physics:GetScene(physics:GetSceneHandle(DefaultPhysicsSceneName))
    if not scene then return CourtLineEnd(eye, aim), nil end
    local ray = RayCastRequest()
    ray.Start, ray.Direction, ray.Distance = eye, aim, lineRange
    ray.ReportMultipleHits = true
    local hits = scene:QueryScene(ray).HitArray
    local nearest, finish, target = lineRange, eye + aim*lineRange, nil
    for i = 1, #hits do
        local hit = hits[i]
        if hit.EntityId ~= shooter and hit.Distance < nearest then
            nearest, finish = hit.Distance, hit.Position
            target = NetBindComponent.IsNetEntityRoleAuthority(hit.EntityId) and hit.EntityId or nil
        end
    end
    return finish, target
end

-- Camera-local tip midway between the two rails in CourtSession.
local function lineMuzzle(eye, yaw, pitch)
    local c, s = math.cos(yaw), math.sin(yaw)
    local cp, sp = math.cos(pitch), math.sin(pitch)
    local right = Vector3(c, s, 0)
    local forward = Vector3(-s*cp, c*cp, sp)
    local up = Vector3(s*sp, -c*sp, cp)
    return eye + (right*0.220 + forward*0.917 - up*0.125)*equipmentScale
end

function Participant:OnActivate()
    self.forward, self.back, self.left, self.right = 0, 0, 0, 0
    self.steer, self.jump = 0, 0
    self.fire, self.fireYaw, self.firePitch = 0, 0, 0
    self.lastFire, self.nextLineTick = 0, 0
    self.racks = require("Scripts.courtracks")
    self.collect, self.lastCollect = 0, 0
    self.yaw, self.pitch, self.steerYaw = 0, 0, 0
    self.brake = false
    self.predictionPhase = 0
    self.held = { forward=0, right=0, yaw=0, steerYaw=0, steer=0, jump=0, brake=false }
    self.listeners = {}
    self.network = CourtInputComponentBusHandler.Connect(self, self.entityId)
    self.seenLine = CourtInputComponentBase.GetLineSerial(self.entityId)
    self.elapsed = 0
    self.sample = 0
    self.tick = TickBus.Connect(self)
    if NetBindComponent.IsNetEntityRoleAutonomous(self.entityId) then
        RenderMeshComponentRequestBus.Event.SetVisibility(self.entityId, false)
        self.grip = require("Scripts.railpose").new()
        local p = TransformBus.Event.GetWorldTranslation(self.entityId)
        local eye = self:FollowOwner(p)
        Debug.Log(string.format("COURT_FIRST owner %.6f %.6f %.6f",p.x,p.y,p.z))
        if eye then Debug.Log(string.format("COURT_FIRST eye %.6f %.6f %.6f",eye.x,eye.y,eye.z)) end
    elseif NetBindComponent.IsNetEntityRoleAuthority(self.entityId) then
        local p = TransformBus.Event.GetWorldTranslation(self.entityId)
        Debug.Log(string.format("COURT_FIRST authority %.6f %.6f %.6f",p.x,p.y,p.z))
    end
end

function Participant:FollowOwner(position, dt)
    local camera = CameraSystemRequestBus.Broadcast.GetActiveCamera()
    if camera and camera:IsValid() then
        local p = position or TransformBus.Event.GetWorldTranslation(self.entityId)
        TransformBus.Event.SetWorldTranslation(camera, p + Vector3(0,0,1.6))
        TransformBus.Event.SetWorldRotationQuaternion(camera, Quaternion.CreateRotationZ(self.yaw) * Quaternion.CreateRotationX(self.pitch))
        local grounded = CharacterGameplayRequestBus.Event.IsOnGround(self.entityId)
        self.body = self.body or require("Scripts.irisbody").new(camera)
        if self.body then self.body:Step(p, self.yaw, grounded, dt or 0) end
        self.rackView = self.rackView or self.racks.NewView(camera)
        if self.rackView then self.racks.UpdateView(self.rackView) end
        local armed = CourtInputComponentBase.GetRailRack(self.entityId) ~= 0
        if not armed and self.racks.InReach(p, self.yaw) then
            DebugDrawRequestBus.Broadcast.DrawTextOnScreen("F  TAKE RAILGUN", Color(0.84,0.91,1,1), 0)
        end
        if dt and self.grip then
            if not self.equipment then
                local children = TransformBus.Event.GetChildren(camera)
                self.equipment = children[1]
                if self.equipment then
                    self.equipmentRest = TransformBus.Event.GetLocalTranslation(self.equipment)
                    self.equipmentCamera = camera
                    self.originalNear = CameraRequestBus.Event.GetNearClipDistance(camera)
                    CameraRequestBus.Event.SetNearClipDistance(camera, self.originalNear*equipmentScale)
                    TransformBus.Event.SetLocalUniformScale(self.equipment, equipmentScale)
                end
            end
            if self.equipment then
                local offset = armed and self.grip:Step(self.body, grounded, dt)*equipmentScale or self.equipmentRest
                TransformBus.Event.SetLocalTranslation(self.equipment, offset)
            end
        end
        if position then return TransformBus.Event.GetWorldTranslation(camera) end
    end
end

function Participant:OnTick(dt)
    self.elapsed = self.elapsed + dt
    if self.elapsed < 0.25 then
        if NetBindComponent.IsNetEntityRoleAutonomous(self.entityId) then self:FollowOwner(nil, dt) end
        return
    end
    if not self.role then
        self.role = "proxy"
        if NetBindComponent.IsNetEntityRoleAuthority(self.entityId) then self.role = "authority"
        elseif NetBindComponent.IsNetEntityRoleAutonomous(self.entityId) then self.role = "owner" end
        if self.role == "authority" then
            self.clock = CourtStepBus.Connect(self, self.entityId)
        elseif self.role == "owner" then
            self:BindControls()
        end
        Debug.Log("CourtSession joined " .. self.role .. " " .. tostring(self.entityId))
    end
    if self.role == "owner" then
        self:FollowOwner(nil, dt)
    end
    if self.role ~= "authority" then
        local slot = CourtInputComponentBase.GetRailRack(self.entityId)
        if self.observedRack ~= slot then
            self.racks.SetClaim(self.entityId, slot)
            self.observedRack = slot
        end
        local serial = CourtInputComponentBase.GetLineSerial(self.entityId)
        if serial ~= self.seenLine then
            self.seenLine = serial
            self:ShowLine(CourtInputComponentBase.GetLineStart(self.entityId), CourtInputComponentBase.GetLineEnd(self.entityId))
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
    local horizontal = function(_, dx) self.yaw = math.atan(math.sin(self.yaw-dx*0.0025), math.cos(self.yaw-dx*0.0025)) end
    local vertical = function(_, dy) self.pitch = math.max(-1.45,math.min(1.45,self.pitch-dy*0.0025)) end
    self:Bind("MouseX", horizontal, nil, horizontal)
    self:Bind("MouseY", vertical, nil, vertical)
    self:Bind("Jump", function() self.jump = (self.jump + 1) % 256 end)
    self:Bind("Brake", function() self.brake = true end, function() self.brake = false end)
    self:Bind("HeavyLine", function()
        self.fire = (self.fire + 1) % 256
        self.fireYaw, self.firePitch = self.yaw, self.pitch
    end)
    self:Bind("Collect", function() self.collect = (self.collect + 1) % 256 end)
end

function Participant:CreateInput(dt)
    -- Keep the fractional step on the input producer. Replaying the captured
    -- command then predicts exactly the same number of sweeps as the first pass.
    self.predictionPhase = self.predictionPhase + math.floor(dt * 1000000 + 0.5) * 128
    local steps = math.floor(self.predictionPhase / 1000000)
    self.predictionPhase = self.predictionPhase % 1000000
    return CourtInputComponentNetworkInput.CreateFromValues(self.forward-self.back, self.right-self.left,
        self.yaw, self.steerYaw, self.steer, self.jump, self.brake, math.min(steps,32),
        self.fire, self.fireYaw, self.firePitch, self.collect)
end

local function readCommand(command, held)
    held.forward, held.right = command:GetForward(), command:GetRight()
    held.yaw, held.steerYaw = command:GetYaw(), command:GetSteerYaw()
    held.steer, held.jump, held.brake = command:GetSteerSequence(), command:GetJumpSequence(), command:GetBrake()
    held.fire, held.fireYaw, held.firePitch = command:GetFireSequence(), command:GetFireYaw(), command:GetFirePitch()
    held.collect = command:GetCollectSequence()
end

function Participant:ProcessInput(command, _)
    readCommand(command, self.held)
    if NetBindComponent.IsNetEntityRoleAutonomous(self.entityId) and
        not NetBindComponent.IsNetEntityRoleAuthority(self.entityId) then
        for _ = 1, command:GetPredictionSteps() do self:ApplyStep(self.held, 1/128) end
    end
end

function Participant:ShowLine(start, finish)
    if self.role == "owner" and self.equipment then
        local grip = TransformBus.Event.GetWorldTM(self.equipment)
        start = grip:GetTranslation() + grip:GetBasisX()*0.220 + grip:GetBasisY()*0.917 - grip:GetBasisZ()*0.125
        self.grip:Fire()
    end
    local blue = Color(0.34, 0.80, 1.0, 1)
    DebugDrawRequestBus.Broadcast.DrawLineLocationToLocation(start, finish, blue, 0.22)
    DebugDrawRequestBus.Broadcast.DrawSphereAtLocation(finish, 0.09, Color(0.85,0.96,1,1), 0.22)
end

function Participant:OnCourtStep(index, dt)
    self:ApplyStep(self.held, dt)
    local cmd = self.held
    local state = CourtInputComponentBase
    if cmd.collect and cmd.collect ~= self.lastCollect then
        self.lastCollect = cmd.collect
        if state.GetRailRack(self.entityId) == 0 then
            local slot = self.racks.InReach(TransformBus.Event.GetWorldTranslation(self.entityId), cmd.yaw)
            if slot then
                self.racks.SetClaim(self.entityId, slot)
                state.SetRailRack(self.entityId, slot)
                self.lastFire = cmd.fire
            end
        end
    end
    if not cmd.fire or cmd.fire == self.lastFire then return end
    self.lastFire = cmd.fire
    if state.GetRailRack(self.entityId) == 0 or index < self.nextLineTick then return end
    local yaw, pitch = cmd.fireYaw, cmd.firePitch
    if not (math.abs(yaw) <= math.pi + 0.001 and math.abs(pitch) <= 1.451) then return end
    local eye = TransformBus.Event.GetWorldTranslation(self.entityId) + Vector3(0,0,1.6)
    local aim = Vector3(-math.sin(yaw)*math.cos(pitch), math.cos(yaw)*math.cos(pitch), math.sin(pitch))
    local finish, target = traceLine(self.entityId, eye, aim)
    if (finish-eye):GetLength() < 0.01 then return end
    local near = lineMuzzle(eye, yaw, pitch)
    local serial = (state.GetLineSerial(self.entityId)+1) % 4294967296
    state.SetLineStart(self.entityId, near)
    state.SetLineEnd(self.entityId, finish)
    state.SetLineSerial(self.entityId, serial)
    self.nextLineTick = index + 64
    if target then
        -- One accepted shot is one hit, applied in the step that accepted it.
        local health = math.max(0, state.GetHealth(target) - placeholderLineDamage)
        state.SetHealth(target, health)
        state.SetHitsTaken(target, (state.GetHitsTaken(target)+1) % 65536)
        state.SetHitsLanded(self.entityId, (state.GetHitsLanded(self.entityId)+1) % 65536)
        state.SetLastHitShot(self.entityId, serial)
        Debug.Log(string.format("COURT_HIT %s %d %s %.1f %d", tostring(self.entityId), serial, tostring(target), health, index))
    end
end

function Participant:ApplyStep(command, dt)
    local id = self.entityId
    local state = CourtInputComponentBase
    local v = state.GetVelocity(id)
    local forward = math.max(-1,math.min(1,command.forward))
    local right = math.max(-1,math.min(1,command.right))
    local freshSteer = command.steer ~= state.GetLastSteer(id)
    local freshJump = command.jump ~= state.GetLastJump(id)
    state.SetLastSteer(id,command.steer)
    state.SetLastJump(id,command.jump)
    local grounded = CharacterGameplayRequestBus.Event.IsOnGround(id) and v.z <= 0
    local steering = state.GetSteering(id)
    local heading = state.GetHeading(id)
    if freshSteer then heading=command.steerYaw; steering=true end
    local brake=command.brake
    if grounded or brake or (forward==0 and right==0) then steering=false end
    state.SetHeading(id,heading)
    state.SetSteering(id,steering)
    local yaw = grounded and command.yaw or heading
    local length = math.max(1, math.sqrt(forward*forward + right*right))
    local dirX = (right*math.cos(yaw)-forward*math.sin(yaw))/length
    local dirY = (forward*math.cos(yaw)+right*math.sin(yaw))/length
    local x,y,z=v.x,v.y,v.z
    local before
    if grounded then
        before = TransformBus.Event.GetWorldTranslation(id)
        local along = x*dirX + y*dirY
        local speed = math.max(runSpeed, math.min(maxRunSpeed, along + runAcceleration*dt))
        if freshJump and along >= runSpeed-0.05 and not brake then
            speed = math.min(maxCarrySpeed, speed + runningJumpGain)
        end
        x,y,z=dirX*speed,dirY*speed,freshJump and 5.6 or 0
    else
        z=z-13*dt
        if brake or steering then
            local speed = math.max(runSpeed, math.min(maxCarrySpeed, math.sqrt(x*x+y*y)))
            local targetX,targetY=dirX*speed,dirY*speed
            if brake then targetX,targetY=0,0 end
            local dx,dy=targetX-x,targetY-y
            local distance=math.sqrt(dx*dx+dy*dy)
            local step=(brake and 25 or 15)*dt
            if distance<=step then x,y=targetX,targetY
            else x,y=x+dx*step/distance,y+dy*step/distance end
        end
    end
    local velocity=Vector3(x,y,z)
    NetworkCharacterRequestBus.Event.TryMoveWithVelocity(id,velocity,dt)
    if before then
        -- Build launch speed from distance actually gained, including a
        -- slide along an obstacle. Pushing into a wall cannot bank a boost.
        local actual = (TransformBus.Event.GetWorldTranslation(id) - before) / dt
        velocity = Vector3(actual.x, actual.y, z)
    end
    state.SetVelocity(id,velocity)
end

function Participant:OnDeactivate()
    self.racks.SetClaim(self.entityId, 0)
    if self.body then self.body:Release() end
    if self.equipment then
        TransformBus.Event.SetLocalTranslation(self.equipment, self.equipmentRest)
        TransformBus.Event.SetLocalUniformScale(self.equipment, 1)
        CameraRequestBus.Event.SetNearClipDistance(self.equipmentCamera, self.originalNear)
    end
    if self.clock then self.clock:Disconnect() end
    self.tick:Disconnect()
    self.network:Disconnect()
    for _, listener in ipairs(self.listeners) do listener.connection:Disconnect() end
    if self.role then Debug.Log("CourtSession left " .. self.role .. " " .. tostring(self.entityId)) end
end

return Participant
