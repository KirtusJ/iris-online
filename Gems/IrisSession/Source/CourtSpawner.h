#pragma once

#include <AzCore/Serialization/SerializeContext.h>
#include <AzCore/std/algorithm.h>
#include <AzCore/std/containers/unordered_map.h>
#include <Multiplayer/Components/SimplePlayerSpawnerComponent.h>
#include <Multiplayer/NetworkEntity/NetworkEntityHandle.h>

namespace IrisSession
{
    // Keep the authored spawn order and stock prefab lifecycle. Prefer a point
    // whose previous owner has left when a connection replaces another player.
    class CourtSpawner final : public Multiplayer::SimplePlayerSpawnerComponent
    {
    public:
        AZ_COMPONENT(IrisSession::CourtSpawner, "{86D42602-2F41-4089-98E0-D83A22877612}", Multiplayer::SimplePlayerSpawnerComponent);

        static void Reflect(AZ::ReflectContext* context)
        {
            if (auto* serialize = azrtti_cast<AZ::SerializeContext*>(context))
            {
                serialize->Class<CourtSpawner, Multiplayer::SimplePlayerSpawnerComponent>()->Version(1);
            }
        }

    private:
        Multiplayer::NetworkEntityHandle OnPlayerJoin(uint64_t userId, const Multiplayer::MultiplayerAgentDatum& agent) override
        {
            const uint32_t count = GetSpawnPointCount();
            if (!count) { return {}; }
            const uint32_t first = GetNextSpawnPointIndex();
            uint32_t selected = first;
            for (uint32_t offset = 0; offset < count; ++offset)
            {
                const uint32_t index = (first + offset) % count;
                if (AZStd::none_of(m_assignments.begin(), m_assignments.end(),
                    [index](const auto& entry) { return entry.second == index; }))
                {
                    selected = index;
                    break;
                }
            }
            SetNextSpawnPointIndex(selected);
            auto player = SimplePlayerSpawnerComponent::OnPlayerJoin(userId, agent);
            if (player) { m_assignments[player.GetNetEntityId()] = selected; }
            return player;
        }

        void OnPlayerLeave(Multiplayer::ConstNetworkEntityHandle player, const Multiplayer::ReplicationSet& entities,
            AzNetworking::DisconnectReason reason) override
        {
            m_assignments.erase(player.GetNetEntityId());
            SimplePlayerSpawnerComponent::OnPlayerLeave(player, entities, reason);
        }

        void Deactivate() override
        {
            m_assignments.clear();
            SimplePlayerSpawnerComponent::Deactivate();
        }

        AZStd::unordered_map<Multiplayer::NetEntityId, uint32_t> m_assignments;
    };
}
