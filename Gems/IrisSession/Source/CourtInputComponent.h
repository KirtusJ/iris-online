#pragma once

// O3DE generates unused editor mirrors for runtime-only rewindable properties.
#ifdef __clang__
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wunused-private-field"
#endif
#include <Source/AutoGen/CourtInputComponent.AutoComponent.h>
#ifdef __clang__
#pragma clang diagnostic pop
#endif

namespace IrisSession
{
    class CourtInputComponent final : public CourtInputComponentBase
    {
    public:
        AZ_MULTIPLAYER_COMPONENT(IrisSession::CourtInputComponent, s_courtInputComponentConcreteUuid, CourtInputComponentBase);
        static void Reflect(AZ::ReflectContext* context);

        void OnActivate(Multiplayer::EntityIsMigrating) override {}
        void OnDeactivate(Multiplayer::EntityIsMigrating) override {}
        bool SerializeStateDeltaMessage(Multiplayer::ReplicationRecord& record, AzNetworking::ISerializer& serializer) override;
    };
}
