-- EXPERIMENTAL (Z4, opt-in; not part of the game unless a test project is prepared with it):
-- "option 1" from docs/audits/2026-12-01-z4-verification.md. Prepare a test project with
-- `tools/air_scene.py prepare <dir> --session --input-steps` (or --maneuvers / --damage).
--
-- Authority: OnCourtStep no longer moves the character; it adds one step of credit per 128 Hz tick.
-- ProcessInput applies the input's own PredictionSteps (fixed 1/128 s) with that input's controls,
-- exactly as the owner predicted them, as long as credit allows. Credit may borrow up to
-- Z4_BORROW steps (inputs can be processed before the same frame's ticks) and saves up to
-- Z4_CREDIT_CAP. Total movement therefore stays bounded by the server's 128 Hz clock: a client
-- cannot gain speed by claiming extra steps. Firing, hits and collection stay on the tick.
local z4BaseApply, z4BaseStep, z4BaseProcess = Participant.ApplyStep, Participant.OnCourtStep, Participant.ProcessInput
local Z4_CREDIT_CAP, Z4_BORROW = 32, 8
function Participant:ApplyStep(command, dt)
    if self.z4InTick then return end           -- the tick no longer moves the authority
    return z4BaseApply(self, command, dt)
end
function Participant:OnCourtStep(index, dt)
    -- Start full: inputs queued during join would otherwise outrun the first ticks.
    self.z4Credit = math.min(Z4_CREDIT_CAP, (self.z4Credit or Z4_CREDIT_CAP) + 1)
    self.z4Stride = self.z4Stride or index
    self.finishedStride = true                -- the driver's per-tick stride log no longer applies
    self.z4InTick = true
    z4BaseStep(self, index, dt)
    self.z4InTick = false
end
function Participant:ProcessInput(command, dt)
    z4BaseProcess(self, command, dt)          -- reads controls (owner also predicts here)
    if not NetBindComponent.IsNetEntityRoleAuthority(self.entityId) then return end
    local wanted = command:GetPredictionSteps()
    local credit = self.z4Credit or Z4_CREDIT_CAP
    local steps = math.max(0, math.min(wanted, credit + Z4_BORROW))
    self.z4Credit = credit - steps
    for _ = 1, steps do
        -- Test record: the same COURT_STRIDE the driver logged per tick, now per applied step.
        local measure = self.lane == "west" and self.held.forward > 0 and not self.z4FinishedStride
        local before = measure and TransformBus.Event.GetWorldTranslation(self.entityId)
        z4BaseApply(self, self.held, 1/128)
        if before then
            local d = (TransformBus.Event.GetWorldTranslation(self.entityId) - before) * 128
            self.z4Stride = (self.z4Stride or 0) + 1
            Debug.Log(string.format("COURT_STRIDE %d %.4f %.4f", self.z4Stride, math.sqrt(d.x*d.x + d.y*d.y), d.z))
            if d.z > 3 then self.z4FinishedStride = true end
        end
    end
    if steps < wanted then
        self.z4Clipped = (self.z4Clipped or 0) + (wanted - steps)
        Debug.Log(string.format("Z4_CLIPPED %d of %d (total %d)", wanted - steps, wanted, self.z4Clipped))
    end
end
