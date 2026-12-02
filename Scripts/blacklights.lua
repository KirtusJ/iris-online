local Base = require("Scripts.participant")
local Motion = require("Scripts.blacklightsmotion")
local Arcade = {Properties={}}
for key,method in pairs(Base) do
    if type(method)=="function" then Arcade[key]=method end
end

function Arcade:OnActivate()
    self.motion = Motion.new()
    Base.OnActivate(self)
end

function Arcade:FollowOwner(position,dt)
    local camera = CameraSystemRequestBus.Broadcast.GetActiveCamera()
    if not camera or not camera:IsValid() then return end
    local p = position or TransformBus.Event.GetWorldTranslation(self.entityId)
    TransformBus.Event.SetWorldTranslation(camera,p+Vector3(0,0,1.6))
    TransformBus.Event.SetWorldRotationQuaternion(camera,Quaternion.CreateRotationZ(self.yaw)*Quaternion.CreateRotationX(self.pitch))
    self.body = self.body or require("Scripts.irisbody").new(camera)
    if self.body then self.body:Step(p,self.yaw,CharacterGameplayRequestBus.Event.IsOnGround(self.entityId),dt or 0) end
    local status = CourtInputComponentBase.GetArcadeStatus(self.entityId)
    local text = ({"MOVE TO TUNE","TUNE READY","RECOVERING","HIGH BRIDGE  /  TRANSIT","RETURNING"})[status+1]
    DebugDrawRequestBus.Broadcast.DrawTextOnScreen("IRIS ONLINE   /   BLACKLIGHTS     "..(text or ""),Color(.85,.93,1,1),0)
    if position then return TransformBus.Event.GetWorldTranslation(camera) end
end

local function transit(p)
    return p.x>=-6.32 and p.x<=8.32 and math.abs(p.y-6)<=.99 and p.z>=8.6 and p.z<11.2
end

function Arcade:OnCourtStep(tick,dt)
    local state,id = CourtInputComponentBase,self.entityId
    Base.OnCourtStep(self,tick,dt)
    local life=state.GetLife(id)
    if life~=self.motionLife then
        self.motion,self.motionLife,self.readyAt=Motion.new(),life,tick
    end
    local p=TransformBus.Event.GetWorldTranslation(id)
    if tick%8==0 and not self.downTick then self.motion:observe(tick,p.x,p.y,p.z,false) end
    local status = self.downTick and 4 or transit(p) and 3 or tick<self.readyAt and 2 or self.motion:canFlick(tick) and 1 or 0
    if status~=state.GetArcadeStatus(id) then state.SetArcadeStatus(id,status) end
end

-- Target disks face the viewer. The world ray and target use the same eye,
-- axis and distance parameter. Solid geometry wins a tie at the target plane.
local function diskHit(eye,dir,center,radius)
    local dx,dy=center.x-eye.x,center.y-eye.y
    local length=math.sqrt(dx*dx+dy*dy)
    if length<.01 then return end
    local projection=(dir.x*dx+dir.y*dy)/length
    if projection<.0001 then return end
    local t=length/projection
    return (eye+dir*t-center):GetLengthSq()<=radius*radius and t or nil
end

function Arcade:OnCourtCombatStep(tick)
    local state,id,cmd=CourtInputComponentBase,self.entityId,self.held
    if cmd.life~=state.GetLife(id) or not cmd.fire or cmd.fire==self.lastFire then return end
    self.lastFire=cmd.fire
    if self.downTick and self.downTick~=tick then return end
    if state.GetArcadeStatus(id)~=1 or tick<self.readyAt then return end
    local yaw,pitch=cmd.fireYaw,cmd.firePitch
    if not (math.abs(yaw)<=math.pi+.001 and math.abs(pitch)<=1.451) then return end
    local physics=GetPhysicsSystem()
    local scene=physics and physics:GetScene(physics:GetSceneHandle(DefaultPhysicsSceneName))
    if not scene then return end
    local p=TransformBus.Event.GetWorldTranslation(id)
    local eye=p+Vector3(0,0,1.6)
    local dir=Vector3(-math.sin(yaw)*math.cos(pitch),math.cos(yaw)*math.cos(pitch),math.sin(pitch))
    local ray=RayCastRequest()
    ray.Start,ray.Direction,ray.Distance,ray.ReportMultipleHits=eye,dir,65,true
    local nearest,target=65,nil
    local result=scene:QueryScene(ray)
    local hits=result.HitArray
    for i=1,#hits do
        local hit=hits[i]
        if not self.racks.players[tostring(hit.EntityId)] then nearest=math.min(nearest,hit.Distance) end
    end
    for _,peer in pairs(self.racks.players) do
        if peer~=self and state.GetHealth(peer.entityId)>0 then
            local foot=TransformBus.Event.GetWorldTranslation(peer.entityId)
            local a=diskHit(eye,dir,foot+Vector3(0,0,1.58),.15)
            local b=diskHit(eye,dir,foot+Vector3(0,0,1.12),.20)
            local t=math.min(a or math.huge,b or math.huge)
            if t<nearest then nearest,target=t,peer end
        end
    end
    self.readyAt=tick+640
    if target then
        state.SetHealth(target.entityId,0)
        target.downTick=tick
        self.readyAt=tick
    end
    state.SetShotResult(id,target and 4 or 0)
    state.SetLineStart(id,eye+Vector3(.17*math.cos(yaw),.17*math.sin(yaw),-.13))
    state.SetLineEnd(id,eye+dir*nearest)
    state.SetLineSerial(id,(state.GetLineSerial(id)+1)%4294967296)
end

function Arcade:ShowLine(start,finish)
    DebugDrawRequestBus.Broadcast.DrawLineLocationToLocation(start,finish,Color(.73,.89,1,1),.09)
end

return Arcade

