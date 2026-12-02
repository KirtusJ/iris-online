local Participant = { Properties = {} }
local runSpeed, maxRunSpeed, runAcceleration = 7.5, 10.5, 3.5
local runningJumpGain, maxCarrySpeed = 1.5, 12
local strafeLimit, sideComponentLimit = 14.4, 3.6
local jumpWindowTicks = 15

-- Keep camera-relative equipment inside the capsule at contact. Scaling every
-- offset about the eye preserves its projected outline, including bob and kick.
local equipmentScale = 0.27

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
    self.combat = require("Scripts.courtcombat")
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
        self.spawn=p
        self.racks.players[tostring(self.entityId)]=self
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
        local state,id=CourtInputComponentBase,self.entityId
        local hp,protection=state.GetHealth(id),state.GetProtection(id)
        local hud=string.format("HP %d   SUIT %s",hp,state.GetSuitRack(id)==0 and "--" or tostring(protection))
        if self.lastHp and hp<self.lastHp then
            self.incoming,self.incomingUntil=string.format("HIT  -%d HP",self.lastHp-hp),self.elapsed+.8
        elseif self.lastProtection and protection<self.lastProtection and state.GetSuitRack(id)~=0 then
            self.incoming,self.incomingUntil="SUIT ABSORBED HIT",self.elapsed+.8
        end
        self.lastHp,self.lastProtection=hp,protection
        if self.incomingUntil and self.elapsed<self.incomingUntil then hud=hud.."    "..self.incoming end
        if hp==0 then hud=hud.."  /  DOWN"
        elseif not armed and self.racks.InReach(p,self.yaw) then hud=hud.."    F  TAKE RAILGUN"
        elseif state.GetSuitRack(id)==0 and self.racks.SuitInReach(p,self.yaw) then hud=hud.."    F  FIT FIELD SUIT" end
        if self.feedbackUntil and self.elapsed<self.feedbackUntil then hud=hud.."    "..self.feedback end
        DebugDrawRequestBus.Broadcast.DrawTextOnScreen(hud,Color(.84,.91,1,1),0)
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
        local state,id=CourtInputComponentBase,self.entityId
        self:PoseSuit(self.role=="owner" and self.yaw or state.GetSuitHeading(id)*math.pi/128,self.role=="owner")
        local serial = state.GetLineSerial(id)
        if serial ~= self.seenLine then
            if self.role=="owner" then
                self.feedback=({"CLEAR","COVER","SUIT HIT","HEALTH HIT","OPPONENT DOWN"})[state.GetShotResult(id)+1]
                self.feedbackUntil=self.elapsed+.65
            end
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
    local pace = self.walkSpeedScale or 1
    return CourtInputComponentNetworkInput.CreateFromValues((self.forward-self.back)*pace, (self.right-self.left)*pace,
        self.yaw, self.steerYaw, self.steer, self.jump, self.brake, math.min(steps,32),
        self.fire, self.fireYaw, self.firePitch, self.collect, CourtInputComponentBase.GetLife(self.entityId))
end

local function readCommand(command, held)
    held.forward, held.right = command:GetForward(), command:GetRight()
    held.yaw, held.steerYaw = command:GetYaw(), command:GetSteerYaw()
    held.steer, held.jump, held.brake = command:GetSteerSequence(), command:GetJumpSequence(), command:GetBrake()
    held.fire, held.fireYaw, held.firePitch = command:GetFireSequence(), command:GetFireYaw(), command:GetFirePitch()
    held.collect, held.life = command:GetCollectSequence(), command:GetInputLife()
end

function Participant:ProcessInput(command, _)
    readCommand(command, self.held)
    if NetBindComponent.IsNetEntityRoleAutonomous(self.entityId) and
        not NetBindComponent.IsNetEntityRoleAuthority(self.entityId) then
        if self.held.life~=CourtInputComponentBase.GetLife(self.entityId) or CourtInputComponentBase.GetHealth(self.entityId)==0 then return end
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
    local state,id=CourtInputComponentBase,self.entityId
    if self.downTick then
        if index-self.downTick>=256 then self.combat.Respawn(self) end
        return
    end
    local cmd=self.held
    if cmd.life~=state.GetLife(id) then return end
    if self.inputLife~=cmd.life then
        self.lastFire,self.lastCollect,self.inputLife=cmd.fire,cmd.collect,cmd.life
        state.SetLastJump(id,cmd.jump)
        state.SetLastSteer(id,cmd.steer)
    end
    self:ApplyStep(cmd,dt)
    if state.GetSuitRack(id)~=0 then
        local angle=math.floor(cmd.yaw*128/math.pi+.5)%256
        state.SetSuitHeading(id,angle)
        self:PoseSuit(angle*math.pi/128,false)
    end
end

function Participant:PoseSuit(yaw,owner)
    local slot=CourtInputComponentBase.GetSuitRack(self.entityId)
    if self.suitSlot~=slot then
        self.racks.ReleaseSuit(self)
        self.suitSlot=slot
    end
    local suit=self.racks.suits[slot]
    if suit then suit:Pose(self,TransformBus.Event.GetWorldTranslation(self.entityId),yaw,owner,owner and self.body) end
end

function Participant:OnCourtCombatStep(index)
    local cmd = self.held
    if cmd.life ~= CourtInputComponentBase.GetLife(self.entityId) then return end
    if self.downTick and self.downTick~=index then return end
    local state = CourtInputComponentBase
    if not self.downTick and cmd.collect and cmd.collect ~= self.lastCollect then
        self.lastCollect = cmd.collect
        local p=TransformBus.Event.GetWorldTranslation(self.entityId)
        local suitSlot=state.GetSuitRack(self.entityId)==0 and self.racks.SuitInReach(p,cmd.yaw)
        if suitSlot then
            state.SetSuitRack(self.entityId,suitSlot)
            state.SetProtection(self.entityId,40)
            Debug.Log(string.format("COURT_PICKUP tick=%d id=%s life=%d item=suit rack=%d",index,tostring(self.entityId),cmd.life,suitSlot))
            self:PoseSuit(cmd.yaw,false)
        elseif state.GetRailRack(self.entityId) == 0 then
            local slot = self.racks.InReach(p, cmd.yaw)
            if slot then
                self.racks.SetClaim(self.entityId, slot)
                state.SetRailRack(self.entityId, slot)
                Debug.Log(string.format("COURT_PICKUP tick=%d id=%s life=%d item=rail rack=%d",index,tostring(self.entityId),cmd.life,slot))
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
    local finish,target,contact=self.combat.Trace(self,eye,aim)
    if not finish then return end
    local serial=(state.GetLineSerial(self.entityId)+1) % 4294967296
    local absorbed,lost,dead=0,0,false
    if target then absorbed,lost,dead=self.combat.Damage(target,index) end
    local result=dead and 4 or lost>0 and 3 or absorbed>0 and 2 or contact~="clear" and 1 or 0
    state.SetShotResult(self.entityId,result)
    local velocity=state.GetVelocity(self.entityId)
    local speed=math.sqrt(velocity.x*velocity.x+velocity.y*velocity.y)
    local grounded=CharacterGameplayRequestBus.Event.IsOnGround(self.entityId) and velocity.z<=0
    Debug.Log(string.format("COURT_SHOT tick=%d id=%s life=%d shot=%d target=%s target_life=%d contact=%s absorbed=%d lost=%d hp=%d protection=%d speed=%.2f airborne=%d result=%d",
        index,tostring(self.entityId),state.GetLife(self.entityId),serial,target and tostring(target.entityId) or "-",
        target and state.GetLife(target.entityId) or 0,contact,absorbed,lost,target and state.GetHealth(target.entityId) or 0,
        target and state.GetProtection(target.entityId) or 0,speed,grounded and 0 or 1,result))
    local near = lineMuzzle(eye, yaw, pitch)
    state.SetLineStart(self.entityId, near)
    state.SetLineEnd(self.entityId, finish)
    state.SetLineSerial(self.entityId,serial)
    self.nextLineTick = index + 64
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
    local buffer = freshJump and jumpWindowTicks or state.GetJumpBufferTicks(id)
    local landing = state.GetLandingTicks(id)
    if grounded and v.z < 0 then landing = jumpWindowTicks end
    local steering = state.GetSteering(id)
    local heading = state.GetHeading(id)
    if freshSteer then heading=command.steerYaw; steering=true end
    local brake=command.brake
    if grounded or brake or (forward==0 and right==0) then steering=false end
    state.SetHeading(id,heading)
    state.SetSteering(id,steering)
    local sideStrafe = not grounded and steering and forward == 0 and right ~= 0
    local yaw = (grounded or sideStrafe) and command.yaw or heading
    local length = math.max(1, math.sqrt(forward*forward + right*right))
    local dirX = (right*math.cos(yaw)-forward*math.sin(yaw))/length
    local dirY = (forward*math.cos(yaw)+right*math.sin(yaw))/length
    local x,y,z=v.x,v.y,v.z
    local before = TransformBus.Event.GetWorldTranslation(id)
    if grounded then
        local jumping = buffer > 0
        local along = x*dirX + y*dirY
        local carry = math.sqrt(x*x+y*y)
        local speed = math.max(runSpeed, math.min(maxRunSpeed, along + runAcceleration*dt))
        -- A correction can replay the jump edge together with the next side
        -- input. A running takeoff inherits the actual approach in either case.
        if (landing>0 or jumping) and carry>=runSpeed-.05 and along>=-.15*carry and not brake then
            speed = math.min(strafeLimit, carry)
            if jumping and along>=.85*carry then
                speed = math.max(speed,math.min(maxCarrySpeed,carry+runningJumpGain))
            end
            x,y = x*speed/carry,y*speed/carry
        else
            landing = 0
            if jumping and along>=runSpeed-.05 and not brake then
                speed = math.min(maxCarrySpeed,speed+runningJumpGain)
            end
            x,y = dirX*speed,dirY*speed
        end
        z = jumping and 5.6 or 0
        if jumping then buffer,landing = 0,0 end
    else
        landing = 0
        z=z-13*dt
        if sideStrafe then
            local component = x*dirX+y*dirY
            local impulse = math.max(0, math.min(15*dt,sideComponentLimit-component))
            x,y = x+dirX*impulse,y+dirY*impulse
            local speed = math.sqrt(x*x+y*y)
            if speed>strafeLimit then x,y=x*strafeLimit/speed,y*strafeLimit/speed end
        elseif brake or steering then
            local speed = math.max(runSpeed, math.min(strafeLimit, math.sqrt(x*x+y*y)))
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
    -- Carry the displacement PhysX allowed, including slides past a baffle.
    local actual = (TransformBus.Event.GetWorldTranslation(id) - before) / dt
    state.SetVelocity(id,Vector3(actual.x,actual.y,z))
    state.SetJumpBufferTicks(id,math.max(0,buffer-1))
    state.SetLandingTicks(id,math.max(0,landing-1))
end

function Participant:OnDeactivate()
    self.racks.ReleaseSuit(self)
    self.racks.players[tostring(self.entityId)]=nil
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
