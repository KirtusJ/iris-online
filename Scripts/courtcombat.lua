local Combat = {}

-- Use the server scene at the firing tick. Armor parts and locomotion capsules
-- overlap, so a plate may be just inside the capsule at the point of entry.
function Combat.Trace(shooter,eye,aim)
    local racks=shooter.racks
    local physics=GetPhysicsSystem()
    local scene=physics and physics:GetScene(physics:GetSceneHandle(DefaultPhysicsSceneName))
    if not scene then return end
    local ray=RayCastRequest()
    ray.Start,ray.Direction,ray.Distance,ray.ReportMultipleHits=eye,aim,45,true
    local result=scene:QueryScene(ray)
    local hits=result.HitArray
    local nearest,worldDistance,plateDistance=45,math.huge,math.huge
    local finish,target,plateWearer,plateName=eye+aim*45
    local contact="clear"
    for i=1,#hits do
        local hit=hits[i]
        local key=tostring(hit.EntityId)
        local suit=racks.suitRegions[key]
        local peer=racks.players[key] or (suit and suit.wearer)
        if peer and peer~=shooter and CourtInputComponentBase.GetHealth(peer.entityId)>0 then
            if suit and hit.Distance<plateDistance then
                plateDistance,plateWearer=hit.Distance,peer
                plateName=GameEntityContextRequestBus.Broadcast.GetEntityName(hit.EntityId)
            end
            if hit.Distance<nearest then
                nearest,finish,target,contact=hit.Distance,hit.Position,peer,"capsule"
            end
        elseif not peer and not suit then
            worldDistance=math.min(worldDistance,hit.Distance)
            if hit.Distance<=nearest then
                nearest,finish,target=hit.Distance,hit.Position,nil
                contact=GameEntityContextRequestBus.Broadcast.GetEntityName(hit.EntityId)
            end
        end
    end
    if target and target==plateWearer and plateDistance<worldDistance then contact=plateName end
    return finish,target,contact
end

function Combat.Damage(target,tick)
    local state,id=CourtInputComponentBase,target.entityId
    local hp,protection=state.GetHealth(id),state.GetProtection(id)
    local absorbed=math.min(25,protection)
    local lost=math.min(hp,25-absorbed)
    state.SetProtection(id,protection-absorbed)
    state.SetHealth(id,hp-lost)
    if hp==lost then target.downTick=tick end
    return absorbed,lost,hp==lost
end

function Combat.Respawn(player)
    local state,id=CourtInputComponentBase,player.entityId
    state.SetRailRack(id,0)
    state.SetSuitRack(id,0)
    state.SetProtection(id,0)
    player.racks.SetClaim(id,0)
    player.racks.ReleaseSuit(player)
    state.SetHealth(id,100)
    state.SetLife(id,state.GetLife(id)+1)
    state.SetVelocity(id,Vector3(0,0,0))
    state.SetLandingTicks(id,0)
    state.SetJumpBufferTicks(id,0)
    state.SetSteering(id,false)
    CharacterControllerRequestBus.Event.SetBasePosition(id,player.spawn)
    TransformBus.Event.SetWorldTranslation(id,player.spawn)
    player.downTick,player.inputLife=nil,nil
    Debug.Log(string.format("COURT_RESPAWN id=%s life=%d",tostring(id),state.GetLife(id)))
end
return Combat
