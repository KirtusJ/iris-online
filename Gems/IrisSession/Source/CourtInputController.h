#pragma once

#include <Source/AutoGen/CourtInputComponent.AutoComponent.h>
#include <Multiplayer/Components/NetBindComponent.h>

namespace IrisSession
{
    class CourtInputComponentController final : public CourtInputComponentControllerBase
    {
    public:
        explicit CourtInputComponentController(CourtInputComponent& parent)
            : CourtInputComponentControllerBase(parent) {}

        void OnActivate(Multiplayer::EntityIsMigrating) override;
        void OnDeactivate(Multiplayer::EntityIsMigrating) override;

    private:
        void AlignCorrectedCapsule();
        Multiplayer::EntityCorrectionEvent::Handler m_corrected{[this]() { AlignCorrectedCapsule(); }};
    };
}
