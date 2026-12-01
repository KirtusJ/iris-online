#pragma once

#include <AzCore/Component/TickBus.h>
#include <AzCore/Console/IConsole.h>
#include <AzCore/Interface/Interface.h>
#include <AzCore/RTTI/BehaviorContext.h>
#include <AzFramework/Physics/PhysicsScene.h>
#include <Multiplayer/IMultiplayer.h>
#include <AzCore/std/containers/array.h>
#include <AzCore/std/sort.h>
#include <chrono>

namespace IrisSession
{
    // One listener per authoritative character. Ordered dispatch keeps the sweep
    // order stable within the scene, including when clients leave and rejoin.
    class CourtStepEvents : public AZ::EBusTraits
    {
    public:
        using BusIdType = AZ::EntityId;
        using BusIdOrderCompare = AZStd::less<BusIdType>;
        static constexpr AZ::EBusAddressPolicy AddressPolicy = AZ::EBusAddressPolicy::ByIdAndOrdered;
        static constexpr AZ::EBusHandlerPolicy HandlerPolicy = AZ::EBusHandlerPolicy::Single;
        virtual void OnCourtStep(AZ::u64 tick, float seconds) = 0;
    };

    using CourtStepBus = AZ::EBus<CourtStepEvents>;

    class CourtStepHandler final : public CourtStepBus::Handler, public AZ::BehaviorEBusHandler
    {
    public:
        AZ_EBUS_BEHAVIOR_BINDER(CourtStepHandler, "{469AAFA5-5576-4505-AFFD-5C3E41FD29D8}", AZ::SystemAllocator, OnCourtStep);
        void OnCourtStep(AZ::u64 tick, float seconds) override { Call(FN_OnCourtStep, tick, seconds); }
    };

    AZ_CVAR(bool, iris_traceClock, false, nullptr, AZ::ConsoleFunctorFlags::DontReplicate,
        "Report completed CourtSession physics steps and independent clock measurements.");

    class CourtClock final : private AZ::TickBus::Handler
    {
    public:
        static void Reflect(AZ::BehaviorContext& context)
        {
            context.EBus<CourtStepBus>("CourtStepBus")->Handler<CourtStepHandler>();
        }

        void Activate() { AZ::TickBus::Handler::BusConnect(); }
        void Deactivate()
        {
            AZ::TickBus::Handler::BusDisconnect();
            DisconnectScene();
        }

    private:
        using Clock = std::chrono::steady_clock;
        static constexpr float Step = 1.0f / 128.0f;
        int GetTickOrder() override { return AZ::TICK_FIRST; }

        void DisconnectScene()
        {
            m_start.Disconnect();
            m_finish.Disconnect();
            m_scene = AzPhysics::InvalidSceneHandle;
            m_completed = 0;
            m_frames = 0;
            m_batch = m_peakBatch = 0;
            m_peakFrameUs = 0;
            m_badStep = false;
        }

        void OnTick(float dt, AZ::ScriptTimePoint) override
        {
            const auto* multiplayer = Multiplayer::GetMultiplayer();
            auto* scenes = AZ::Interface<AzPhysics::SceneInterface>::Get();
            const auto role = multiplayer ? multiplayer->GetAgentType() : Multiplayer::MultiplayerAgentType::Uninitialized;
            const bool host = role == Multiplayer::MultiplayerAgentType::DedicatedServer || role == Multiplayer::MultiplayerAgentType::ClientServer;
            auto scene = host && scenes ? scenes->GetSceneHandle(AzPhysics::DefaultPhysicsSceneName) : AzPhysics::InvalidSceneHandle;
            if (scene != m_scene || (scene != AzPhysics::InvalidSceneHandle && !m_start.IsConnected()))
            {
                DisconnectScene();
                m_scene = scene;
                if (host && scene != AzPhysics::InvalidSceneHandle)
                {
                    scenes->RegisterSceneSimulationStartHandler(scene, m_start);
                    scenes->RegisterSceneSimulationFinishHandler(scene, m_finish);
                    m_epoch = Clock::now();
                }
            }
            if (scene != AzPhysics::InvalidSceneHandle)
            {
                ++m_frames;
                m_batch = 0;
                const int frameUs = static_cast<int>(dt * 1'000'000.0f);
                m_peakFrameUs = AZStd::max(frameUs, m_peakFrameUs);
            }
        }

        AzPhysics::SceneEvents::OnSceneSimulationStartHandler m_start{
            [this](AzPhysics::SceneHandle, float dt)
            {
                if (dt != Step)
                {
                    AZ_Error("IrisSession", m_badStep, "CourtSession requires a 1/128 s PhysX step, received %.9f", dt);
                    m_badStep = true;
                    return;
                }
                m_badStep = false;
                CourtStepBus::Broadcast(&CourtStepEvents::OnCourtStep, m_completed + 1, dt);
            }};

        AzPhysics::SceneEvents::OnSceneSimulationFinishHandler m_finish{
            [this](AzPhysics::SceneHandle, float dt)
            {
                if (dt != Step || m_badStep) { return; }
                ++m_completed;
                ++m_batch;
                if (iris_traceClock)
                {
                    // Completion time minus the step's ideal time (k x 7.8125 ms) from the
                    // epoch. Steps cannot run early, so the session's minimum is the zero
                    // point; the spread above it is how late batching makes a step.
                    const auto nowUs = std::chrono::duration_cast<std::chrono::microseconds>(Clock::now() - m_epoch).count();
                    m_lag[(m_completed - 1) % 128] = nowUs - static_cast<long long>(m_completed) * 1'000'000 / 128;
                }
                m_peakBatch = AZStd::max(m_peakBatch, m_batch);
                if (m_completed % 128 == 0)
                {
                    if (iris_traceClock)
                    {
                        const auto wallUs = std::chrono::duration_cast<std::chrono::microseconds>(Clock::now() - m_epoch).count();
                        const auto hostFrame = Multiplayer::GetNetworkTime()->GetHostFrameId();
                        AZ_Printf("IrisSession", "COURT_CLOCK tick=%llu wall_us=%lld frames=%llu host_frame=%u players=%zu max_batch=%u max_frame_us=%d\n",
                            static_cast<unsigned long long>(m_completed), static_cast<long long>(wallUs),
                            static_cast<unsigned long long>(m_frames), static_cast<unsigned>(hostFrame),
                            CourtStepBus::GetTotalNumOfEventHandlers(), m_peakBatch, m_peakFrameUs);
                        AZStd::array<long long, 128> sorted = m_lag;
                        AZStd::sort(sorted.begin(), sorted.end());
                        AZ_Printf("IrisSession", "COURT_STEPLAG tick=%llu min_us=%lld p50_us=%lld p95_us=%lld max_us=%lld\n",
                            static_cast<unsigned long long>(m_completed), sorted[0], sorted[64], sorted[121], sorted[127]);
                    }
                    m_peakBatch = 0;
                    m_peakFrameUs = 0;
                }
            }};

        AzPhysics::SceneHandle m_scene = AzPhysics::InvalidSceneHandle;
        Clock::time_point m_epoch{};
        AZ::u64 m_completed = 0;
        AZ::u64 m_frames = 0;
        unsigned m_batch = 0, m_peakBatch = 0;
        int m_peakFrameUs = 0;
        bool m_badStep = false;
        AZStd::array<long long, 128> m_lag{};
    };
}
