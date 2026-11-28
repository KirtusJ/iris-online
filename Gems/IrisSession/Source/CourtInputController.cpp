#include "CourtInputController.h"
#include <AzCore/Component/TransformBus.h>
#include <AzFramework/Physics/CharacterBus.h>
#include <Multiplayer/Components/NetworkTransformComponent.h>

namespace IrisSession
{
    void CourtInputComponentController::OnActivate(Multiplayer::EntityIsMigrating)
    {
#if AZ_TRAIT_SERVER
        if (IsNetEntityRoleAuthority() && GetEntity()->GetTransform())
        {
            SetSpawnFoot(GetEntity()->GetTransform()->GetWorldTranslation());
        }
#endif
        if (IsNetEntityRoleAutonomous())
        {
            GetNetBindComponent()->AddEntityCorrectionEventHandler(m_corrected);
        }
    }

    void CourtInputComponentController::OnDeactivate(Multiplayer::EntityIsMigrating)
    {
        m_corrected.Disconnect();
    }

    void CourtInputComponentController::AlignCorrectedCapsule()
    {
        // CourtSession uses unparented character roots. A submillimetre correction
        // can pass Transform::IsClose and still hash differently in Multiplayer.
        // Set the foot and root from the received state before input replay.
        const auto* netTransform = GetEntity()->FindComponent<Multiplayer::NetworkTransformComponent>();
        if (netTransform && GetEntity()->GetTransform())
        {
            const AZ::Vector3 foot = netTransform->GetTranslation();
            Physics::CharacterRequestBus::Event(GetEntity()->GetId(), &Physics::CharacterRequests::SetBasePosition, foot);
            GetEntity()->GetTransform()->SetWorldTranslation(foot);
        }
    }
}
