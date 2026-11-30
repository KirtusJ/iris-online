-- The same complete suit moves between its station and the player who owns it.
local Suit = {Properties={}}
local limb = {Helmet=true, Cuirass=true, Waist=true}
for _,side in ipairs({"Left","Right"}) do
    for _,part in ipairs({"upper arm","lower arm","suit thigh","suit shin","suit boot"}) do
        limb[side.." "..part]=true
    end
end

function Suit:OnActivate()
    self.racks=require("Scripts.courtracks")
    self.slot=GameEntityContextRequestBus.Broadcast.GetEntityName(self.entityId)=="West field suit" and 1 or 2
    self.rest=TransformBus.Event.GetWorldTM(self.entityId)
    self.setup=TickBus.Connect(self)
end

function Suit:OnTick()
    local children=TransformBus.Event.GetChildren(self.entityId)
    if #children==0 then return end
    self.regions,self.upperMeshes,self.joints={},{},{}
    local function visit(id,upper)
        local name=GameEntityContextRequestBus.Broadcast.GetEntityName(id)
        if limb[name] then
            self.regions[#self.regions+1]=id
            self.joints[name]=id
            self.racks.suitRegions[tostring(id)]=self
            TransformBus.Event.SetOnParentChangedBehavior(id,0)
            upper=not string.find(name,"suit",1,true)
        elseif upper then self.upperMeshes[#self.upperMeshes+1]=id end
        local parts=TransformBus.Event.GetChildren(id)
        for i=1,#parts do visit(parts[i],upper) end
    end
    for i=1,#children do visit(children[i],false) end
    self.racks.suits[self.slot]=self
    self.setup:Disconnect()
    self.setup=nil
end

function Suit:Pose(player,p,yaw,isOwner,body)
    self.wearer=player
    if self.hideUpper~=isOwner then
        for _,id in ipairs(self.upperMeshes) do RenderMeshComponentRequestBus.Event.SetVisibility(id,not isOwner) end
        self.hideUpper=isOwner
    end
    if not player then
        self.lastPosition,self.lastYaw=nil,nil
        TransformBus.Event.SetWorldTM(self.entityId,self.rest)
    else
        if not self.lastPosition or p.x~=self.lastPosition.x or p.y~=self.lastPosition.y or p.z~=self.lastPosition.z then
            TransformBus.Event.SetWorldTranslation(self.entityId,p)
            self.lastPosition=p
        end
        if yaw~=self.lastYaw then
            TransformBus.Event.SetWorldRotationQuaternion(self.entityId,Quaternion.CreateRotationZ(yaw))
            self.lastYaw=yaw
        end
    end
    if body or self.posedLegs then
        for i,side in ipairs({"Left","Right"}) do
            local leg=body and body.legs[i]
            for _,pair in ipairs({{"suit thigh","hip"},{"suit shin","knee"}}) do
                local angle=leg and TransformBus.Event.GetLocalRotationQuaternion(leg[pair[2]]) or Quaternion.CreateRotationX(0)
                TransformBus.Event.SetLocalRotationQuaternion(self.joints[side.." "..pair[1]],angle)
            end
        end
        self.posedLegs=not not body
    end
end

function Suit:OnDeactivate()
    if self.setup then self.setup:Disconnect() end
    if self.racks.suits[self.slot]==self then self.racks.suits[self.slot]=nil end
    for _,id in ipairs(self.regions or {}) do self.racks.suitRegions[tostring(id)]=nil end
end
return Suit
