#include "CourtInputController.h"
#include <AzCore/Serialization/SerializeContext.h>
#include <AzNetworking/Serialization/ISerializer.h>
#include <Multiplayer/Components/NetworkTransformComponent.h>

namespace IrisSession
{
    void CourtInputComponent::Reflect(AZ::ReflectContext* context)
    {
        if (auto* serialize = azrtti_cast<AZ::SerializeContext*>(context))
        {
            serialize->Class<CourtInputComponent, CourtInputComponentBase>()->Version(1);
        }
        CourtInputComponentBase::Reflect(context);
    }

    bool CourtInputComponent::SerializeStateDeltaMessage(Multiplayer::ReplicationRecord& record, AzNetworking::ISerializer& serializer)
    {
        const bool valid = CourtInputComponentBase::SerializeStateDeltaMessage(record, serializer);
#if AZ_TRAIT_CLIENT
        // O3DE copies NetworkTransform into the root immediately before entity
        // activation. Predictable translation may be omitted from a resent add.
        // Seed that copy while the owning entity is still inactive. An active
        // entity's subsequent updates and corrections keep their usual semantics.
        if (valid && serializer.GetSerializerMode() == AzNetworking::SerializerMode::WriteToObject &&
            IsNetEntityRoleAutonomous() && GetEntity()->GetState() == AZ::Entity::State::Init)
        {
            auto* networkTransform = GetEntity()->FindComponent<Multiplayer::NetworkTransformComponent>();
            if (networkTransform && networkTransform->HasController())
            {
                auto* controller = static_cast<Multiplayer::NetworkTransformComponentController*>(networkTransform->GetController());
                const auto* owner = static_cast<const CourtInputComponentController*>(GetController());
                controller->SetTranslation(owner->GetSpawnFoot());
            }
        }
#endif
        return valid;
    }
}
