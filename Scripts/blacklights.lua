local Base = require("Scripts.participant")
local Motion = require("Scripts.blacklightsmotion")
local Arcade = {Properties={}}
for key,method in pairs(Base) do
    if type(method)=="function" then Arcade[key]=method end
end

local leases={}
local function child(parent,name)
    local children=TransformBus.Event.GetChildren(parent)
    for i=1,#children do
        if GameEntityContextRequestBus.Broadcast.GetEntityName(children[i])==name then return children[i] end
    end
end

local function targetOffset(dx,dy)
    local d=math.sqrt(dx*dx+dy*dy)
    if d<.001 then return Vector3(0,0,0) end
    local scale=math.min(.32,d*.5)/d
    return Vector3(dx*scale,dy*scale,0)
end

function Arcade:OnTick(dt)
    Base.OnTick(self,dt)
    if self.role~="proxy" then return end
    local camera=CameraSystemRequestBus.Broadcast.GetActiveCamera()
    if not camera or not camera:IsValid() then return end
    if not self.marker then
        local root=TransformBus.Event.GetParentId(camera)
        for slot=1,5 do
            if not leases[slot] then
                self.marker=child(root,"Tune marker "..slot)
                if self.marker then self.markerSlot,leases[slot]=slot,true end
                break
            end
        end
    end
    if not self.marker then return end
    local p=TransformBus.Event.GetWorldTranslation(self.entityId)
    local eye=TransformBus.Event.GetWorldTranslation(camera)
    local dx,dy=eye.x-p.x,eye.y-p.y
    local visible=CourtInputComponentBase.GetHealth(self.entityId)>0
    RenderMeshComponentRequestBus.Event.SetVisibility(self.marker,visible)
    TransformBus.Event.SetWorldTranslation(self.marker,p+targetOffset(dx,dy))
    TransformBus.Event.SetWorldRotationQuaternion(self.marker,Quaternion.CreateRotationZ(math.atan(dx,-dy)))
end

function Arcade:OnDeactivate()
    if self.viewCamera and self.viewCamera:IsValid() and self.restLens then
        CameraRequestBus.Event.SetFovDegrees(self.viewCamera,self.restLens)
    end
    if self.marker then
        TransformBus.Event.SetWorldTranslation(self.marker,Vector3(0,0,-100))
        leases[self.markerSlot]=nil
    end
    Base.OnDeactivate(self)
end

function Arcade:OnActivate()
    self.motion = Motion.new()
    Base.OnActivate(self)
end

function Arcade:BindControls()
    Base.BindControls(self)
    self:Bind("RunnerLens",function() self.fixedLens=not self.fixedLens end)
    self:Bind("QuietWalk",function() self.walkSpeedScale=.20 end,function() self.walkSpeedScale=1 end)
end

-- The lens and arms follow the locally simulated body. The camera's optical
-- centre stays on the same eye and orientation used by Tune on the server.
function Arcade:RunnerView(camera,p,dt)
    local v=CourtInputComponentBase.GetVelocity(self.entityId)
    local ground=CharacterGameplayRequestBus.Event.IsOnGround(self.entityId)
    local speed=math.sqrt(v.x*v.x+v.y*v.y)
    local reset=not self.viewPosition or dt<=0 or dt>.25 or (p-self.viewPosition):GetLengthSq()>2.25
    self.viewPosition=p
    if reset then
        self.runnerEffort,self.landing,self.wasGrounded,self.descent=0,0,ground,0
        self.bodyYaw=self.yaw
    end
    if ground then self.bodyYaw=self.yaw end
    if self.body then self.body:Step(p,self.bodyYaw,ground,dt) end
    self.runnerEffort=self.runnerEffort+(math.min(1,math.max(0,(speed-3)/7.5))-self.runnerEffort)*(1-math.exp(-6*dt))
    self.landing=self.landing*math.exp(-10*dt)
    if ground then
        if not self.wasGrounded then self.landing=math.min(1,self.descent/6) end
        self.descent=0
    else
        self.descent=math.max(self.descent,-v.z)
    end
    self.wasGrounded=ground
    self.viewCamera=camera
    self.restLens=self.restLens or CameraRequestBus.Event.GetFovDegrees(camera)
    local target=self.fixedLens and self.restLens or self.restLens+3*self.runnerEffort
    if not self.lastLens or math.abs(target-self.lastLens)>.015 then
        CameraRequestBus.Event.SetFovDegrees(camera,target)
        self.lastLens=target
    end
    local stride=self.body and math.sin(self.body.stride)*self.body.swing or 0
    local flight=math.max(-1,math.min(1,v.z/5.6))*(self.body and self.body.tuck or 0)
    self.freeArm=self.freeArm or child(camera,"Runner arm")
    if self.freeArm then
        local reach=self.runnerEffort*.022+stride*.028+flight*.014
        TransformBus.Event.SetLocalTranslation(self.freeArm,Vector3(-.102,.168+reach,-.164+reach*.9+.017*self.landing))
        TransformBus.Event.SetLocalRotationQuaternion(self.freeArm,Quaternion.CreateRotationZ(.22)*Quaternion.CreateRotationX(.08+stride*.30+flight*.20))
    end
    return stride,flight
end

function Arcade:FollowOwner(position,dt)
    local camera = CameraSystemRequestBus.Broadcast.GetActiveCamera()
    if not camera or not camera:IsValid() then return end
    local p = position or TransformBus.Event.GetWorldTranslation(self.entityId)
    TransformBus.Event.SetWorldTranslation(camera,p+Vector3(0,0,1.6))
    TransformBus.Event.SetWorldRotationQuaternion(camera,Quaternion.CreateRotationZ(self.yaw)*Quaternion.CreateRotationX(self.pitch))
    self.body = self.body or require("Scripts.irisbody").new(camera)
    local stride,flight=self:RunnerView(camera,p,dt or 0)
    local status = CourtInputComponentBase.GetArcadeStatus(self.entityId)
    local text = ({"MOVE TO TUNE","TUNE READY","RECOVERING","HIGH BRIDGE  /  TRANSIT","RETURNING","PREPARING"})[status+1]
    self.hand=self.hand or child(camera,"Tune hand")
    if self.hand then
        self.lift=(self.lift or 0)+((status==5 and 1 or 0)-(self.lift or 0))*(1-math.exp(-30*(dt or 0)))
        local release=math.max(0,(self.flickUntil or 0)-self.elapsed)/.14
        local swing=(1-self.lift)*stride
        TransformBus.Event.SetLocalTranslation(self.hand,Vector3(.082,.19+.018*release-.021*swing,-.085+.018*self.lift-.013*swing+.010*flight-.010*self.landing))
        TransformBus.Event.SetLocalRotationQuaternion(self.hand,Quaternion.CreateRotationZ(-.20)*Quaternion.CreateRotationX(-.14+.43*self.lift-.21*release-.19*swing+.09*flight))
    end
    DebugDrawRequestBus.Broadcast.DrawTextOnScreen("IRIS ONLINE   /   BLACKLIGHTS     "..(text or ""),Color(.85,.93,1,1),0)
    if position then return TransformBus.Event.GetWorldTranslation(camera) end
end

local function transit(p)
    return p.x>=-17.32 and p.x<=17.32 and math.abs(p.y-12)<=1.92 and p.z>=11.1 and p.z<15.0
end

function Arcade:OnCourtStep(tick,dt)
    local state,id = CourtInputComponentBase,self.entityId
    Base.OnCourtStep(self,tick,dt)
    local life=state.GetLife(id)
    if life~=self.motionLife then
        self.motion,self.motionLife,self.readyAt,self.gesture=Motion.new(),life,tick,nil
    end
    local p=TransformBus.Event.GetWorldTranslation(id)
    if tick%8==0 and not self.downTick then
        local axes=math.max(math.abs(self.held.forward),math.abs(self.held.right))
        self.motion:observe(tick,p.x,p.y,p.z,axes>0 and axes<=.21)
    end
    local status = self.downTick and 4 or transit(p) and 3 or tick<self.readyAt and 2 or self.gesture and 5 or self.motion:canFlick(tick) and 1 or 0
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

local function trace(self,yaw,pitch)
    local state,id=CourtInputComponentBase,self.entityId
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
            foot=foot+targetOffset(eye.x-foot.x,eye.y-foot.y)
            local a=diskHit(eye,dir,foot+Vector3(0,0,1.58),.15)
            local b=diskHit(eye,dir,foot+Vector3(0,0,1.12),.20)
            local t=math.min(a or math.huge,b or math.huge)
            if t<nearest then nearest,target=t,peer end
        end
    end
    return {shooter=self,target=target,start=eye+Vector3(.17*math.cos(yaw),.17*math.sin(yaw),-.13),finish=eye+dir*nearest}
end

local function release(self,tick)
    local state,id,cmd=CourtInputComponentBase,self.entityId,self.held
    if cmd.life~=state.GetLife(id) or self.downTick then self.gesture=nil; return end
    local fresh=cmd.fire and cmd.fire~=self.lastFire
    if fresh then self.lastFire=cmd.fire end
    local status=state.GetArcadeStatus(id)
    if status~=1 and status~=5 then self.gesture=nil; return end
    local gesture=self.gesture
    if gesture then
        if tick<gesture.tick then return end
        self.gesture=nil
        return trace(self,gesture.yaw,gesture.pitch)
    end
    if fresh and math.abs(cmd.fireYaw)<=math.pi+.001 and math.abs(cmd.firePitch)<=1.451 then
        self.gesture={tick=tick+13,yaw=cmd.fireYaw,pitch=cmd.firePitch}
    end
end

local lastTick,lastWorld
function Arcade:OnCourtCombatStep(tick)
    -- All sweeps finish before this broadcast. Read every release against the
    -- same scene, then commit losses and grant resets only to living attackers.
    local world=self.racks.players
    if lastTick==tick and lastWorld==world then return end
    lastTick,lastWorld=tick,world
    local shots={}
    for _,player in pairs(world) do
        local shot=release(player,tick)
        if shot then shots[#shots+1]=shot end
    end
    local state=CourtInputComponentBase
    for _,shot in ipairs(shots) do
        if shot.target then
            state.SetHealth(shot.target.entityId,0)
            shot.target.downTick,shot.target.gesture=tick,nil
        end
    end
    for _,shot in ipairs(shots) do
        local player=shot.shooter
        local id=player.entityId
        player.readyAt=shot.target and not player.downTick and tick or tick+640
        state.SetShotResult(id,shot.target and 4 or 0)
        state.SetLineStart(id,shot.start)
        state.SetLineEnd(id,shot.finish)
        state.SetLineSerial(id,(state.GetLineSerial(id)+1)%4294967296)
    end
end

function Arcade:ShowLine(start,finish)
    if self.role=="owner" then self.flickUntil=self.elapsed+.14 end
    DebugDrawRequestBus.Broadcast.DrawLineLocationToLocation(start,finish,Color(.73,.89,1,1),.09)
end

return Arcade

