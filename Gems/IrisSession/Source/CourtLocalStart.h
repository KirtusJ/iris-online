#pragma once

#include <Atom/RHI/Device.h>
#include <Atom/RHI/FrameEventBus.h>
#include <Atom/RHI/RHISystemInterface.h>
#include <AzCore/Component/TickBus.h>
#include <AzCore/Console/IConsole.h>
#include <AzCore/IO/FileIO.h>
#include <AzCore/Settings/SettingsRegistry.h>
#include <AzCore/std/parallel/atomic.h>

namespace IrisSession
{
    // Used only by the local two-window launcher, before the first connection.
    class CourtLocalStart final : private AZ::TickBus::Handler, private AZ::RHI::FrameEventBus::Handler
    {
    public:
        void Activate()
        {
            bool requested = false;
            auto* settings = AZ::SettingsRegistry::Get();
            if (settings && settings->Get(requested, "/Iris/Court/WaitForLocalStart") && requested)
            {
                AZ::TickBus::Handler::BusConnect();
            }
        }

        void Deactivate()
        {
            AZ::RHI::FrameEventBus::Handler::BusDisconnect();
            AZ::TickBus::Handler::BusDisconnect();
            m_device = nullptr;
        }

    private:
        void OnFrameEnd() override { m_frameFinished.store(true); }

        void OnTick(float, AZ::ScriptTimePoint) override
        {
            if (!m_device)
            {
                auto* rhi = AZ::RHI::RHISystemInterface::Get();
                if (rhi && rhi->GetDeviceCount() > 0)
                {
                    m_device = rhi->GetDevice();
                    AZ::RHI::FrameEventBus::Handler::BusConnect(m_device.get());
                }
                return;
            }
            if (!m_frameFinished.load())
            {
                return;
            }
            if (!m_announced)
            {
                AZ::RHI::FrameEventBus::Handler::BusDisconnect();
                AZ_Printf("IrisSession", "COURT_RENDER_READY\n");
                m_announced = true;
            }
            auto* files = AZ::IO::FileIOBase::GetInstance();
            if (files && files->Exists("@user@/court-connect.ready"))
            {
                Deactivate();
                AZ::Interface<AZ::IConsole>::Get()->PerformCommand("connect");
            }
        }

        AZ::RHI::Ptr<AZ::RHI::Device> m_device;
        AZStd::atomic_bool m_frameFinished{false};
        bool m_announced = false;
    };
}
