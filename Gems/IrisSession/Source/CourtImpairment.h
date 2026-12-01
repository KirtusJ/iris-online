#pragma once

#include <AzCore/Component/TickBus.h>
#include <AzCore/Console/IConsole.h>
#include <AzCore/Interface/Interface.h>
#include <AzCore/Name/Name.h>
#include <AzNetworking/ConnectionLayer/IConnection.h>
#include <AzNetworking/ConnectionLayer/IConnectionSet.h>
#include <AzNetworking/Framework/INetworkInterface.h>
#include <AzNetworking/Framework/INetworking.h>
#include <Multiplayer/MultiplayerConstants.h>

namespace IrisSession
{
    // Test-only network impairment. O3DE's UDP layer already simulates loss,
    // latency and variance per connection (AzNetworking::ConnectionQuality);
    // these settings apply one quality to every multiplayer connection of this
    // process. All default to 0, which leaves connections untouched.
    AZ_CVAR(int32_t, iris_netLossPercent, 0, nullptr, AZ::ConsoleFunctorFlags::DontReplicate,
        "Test only: percentage of outgoing multiplayer packets this process drops.");
    AZ_CVAR(int32_t, iris_netLatencyMs, 0, nullptr, AZ::ConsoleFunctorFlags::DontReplicate,
        "Test only: added latency in ms on this process's outgoing multiplayer packets.");
    AZ_CVAR(int32_t, iris_netVarianceMs, 0, nullptr, AZ::ConsoleFunctorFlags::DontReplicate,
        "Test only: latency variance in ms on this process's outgoing multiplayer packets.");

    class CourtImpairment final : private AZ::TickBus::Handler
    {
    public:
        void Activate() { AZ::TickBus::Handler::BusConnect(); }
        void Deactivate() { AZ::TickBus::Handler::BusDisconnect(); }

    private:
        void OnTick(float, AZ::ScriptTimePoint) override
        {
            const int32_t loss = iris_netLossPercent, latency = iris_netLatencyMs, variance = iris_netVarianceMs;
            if (loss == 0 && latency == 0 && variance == 0)
            {
                return;
            }
            auto* networking = AZ::Interface<AzNetworking::INetworking>::Get();
            auto* network = networking ? networking->RetrieveNetworkInterface(AZ::Name(Multiplayer::MpNetworkInterfaceName)) : nullptr;
            if (!network)
            {
                return;
            }
            network->GetConnectionSet().VisitConnections([=](AzNetworking::IConnection& connection)
            {
                auto& quality = connection.GetConnectionQuality();
                quality.m_lossPercentage = loss;
                quality.m_latencyMs = AZ::TimeMs{ latency };
                quality.m_varianceMs = AZ::TimeMs{ variance };
            });
            if (!m_announced)
            {
                AZ_Printf("IrisSession", "COURT_IMPAIRMENT loss=%d latency_ms=%d variance_ms=%d\n", loss, latency, variance);
                m_announced = true;
            }
        }

        bool m_announced = false;
    };
}
