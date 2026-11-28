#pragma once

#include <Source/AutoGen/CourtInputComponent.AutoComponent.h>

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
