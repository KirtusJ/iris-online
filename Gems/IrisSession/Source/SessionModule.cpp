#include <AzCore/Component/Component.h>
#include <AzCore/Module/Module.h>
#include <AzCore/Serialization/SerializeContext.h>
#include <Source/AutoGen/AutoComponentTypes.h>
#include "CourtClock.h"
#include "CourtSpawner.h"
#include "CourtImpairment.h"
#include <AzFramework/Physics/Common/PhysicsSceneQueries.h>
#if AZ_TRAIT_CLIENT
#include "CourtLocalStart.h"
#include <Atom/Feature/Utils/FrameCaptureBus.h>
#include <AzCore/Console/IConsole.h>
#endif

namespace IrisSession
{
    // The placeholder interacts only with the court's static geometry.
    AZ::Vector3 CourtLineEnd(const AZ::Vector3& eye, const AZ::Vector3& aim)
    {
        auto* scenes = AZ::Interface<AzPhysics::SceneInterface>::Get();
        const auto scene = scenes ? scenes->GetSceneHandle(AzPhysics::DefaultPhysicsSceneName) : AzPhysics::InvalidSceneHandle;
        if (scene == AzPhysics::InvalidSceneHandle || !aim.IsFinite() || aim.IsZero())
        {
            return eye;
        }
        AzPhysics::RayCastRequest ray;
        ray.m_start = eye;
        ray.m_direction = aim.GetNormalized();
        ray.m_distance = 45.0f;
        ray.m_queryType = AzPhysics::SceneQuery::QueryType::Static;
        const auto hits = scenes->QueryScene(scene, &ray);
        return hits ? hits.m_hits.front().m_position : eye + ray.m_direction * ray.m_distance;
    }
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
                behavior->Method("CourtLineEnd", &CourtLineEnd);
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
        void Activate() override
        {
            RegisterMultiplayerComponents();
            m_clock.Activate();
            m_impairment.Activate();
#if AZ_TRAIT_CLIENT
            m_localStart.Activate();
#endif
        }
        void Deactivate() override
        {
#if AZ_TRAIT_CLIENT
            m_localStart.Deactivate();
#endif
            m_impairment.Deactivate();
            m_clock.Deactivate();
        }

    private:
        CourtClock m_clock;
        CourtImpairment m_impairment;
#if AZ_TRAIT_CLIENT
        CourtLocalStart m_localStart;
#endif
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
