#include <AzCore/Component/Component.h>
#include <AzCore/Module/Module.h>
#include <AzCore/Serialization/SerializeContext.h>
#include <Source/AutoGen/AutoComponentTypes.h>
#include "CourtClock.h"
#include "CourtSpawner.h"
#if AZ_TRAIT_CLIENT
#include <Atom/Feature/Utils/FrameCaptureBus.h>
#include <AzCore/Console/IConsole.h>
#endif

namespace IrisSession
{
#if AZ_TRAIT_CLIENT
    void iris_captureCourt([[maybe_unused]] const AZ::ConsoleCommandContainer& arguments)
    {
        using Capture = AZ::Render::FrameCaptureRequestBus;
        Capture::Broadcast(&Capture::Events::CaptureScreenshot, "@user@/court.png");
    }
    AZ_CONSOLEFREEFUNC(iris_captureCourt, AZ::ConsoleFunctorFlags::DontReplicate,
        "Save the current game window to court.png in this client's user directory.");
#endif
    class SessionSystem final : public AZ::Component
    {
    public:
        AZ_COMPONENT(SessionSystem, "{52C2A3B3-FCA9-409B-A3D6-918AA460B0F2}");
        static void Reflect(AZ::ReflectContext* context)
        {
            if (auto* behavior = azrtti_cast<AZ::BehaviorContext*>(context))
            {
                CourtClock::Reflect(*behavior);
            }
            if (auto* serialization = azrtti_cast<AZ::SerializeContext*>(context))
            {
                serialization->Class<SessionSystem, AZ::Component>()->Version(1);
            }
        }
        static void GetRequiredServices(AZ::ComponentDescriptor::DependencyArrayType& required)
        {
            required.push_back(AZ_CRC_CE("MultiplayerService"));
        }
        void Activate() override { RegisterMultiplayerComponents(); m_clock.Activate(); }
        void Deactivate() override { m_clock.Deactivate(); }

    private:
        CourtClock m_clock;
    };

    class SessionModule final : public AZ::Module
    {
    public:
        AZ_RTTI(SessionModule, "{BC111063-DD73-45E0-AC0D-5901CCEA8974}", AZ::Module);
        AZ_CLASS_ALLOCATOR(SessionModule, AZ::SystemAllocator);
        SessionModule()
        {
            m_descriptors.push_back(SessionSystem::CreateDescriptor());
            m_descriptors.push_back(CourtSpawner::CreateDescriptor());
            CreateComponentDescriptors(m_descriptors);
        }
        AZ::ComponentTypeList GetRequiredSystemComponents() const override
        {
            return { azrtti_typeid<SessionSystem>() };
        }
    };
}
AZ_DECLARE_MODULE_CLASS(Gem_IrisSession, IrisSession::SessionModule)
