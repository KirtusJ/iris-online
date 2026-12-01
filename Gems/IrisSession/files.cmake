get_property(multiplayer_gem_root GLOBAL PROPERTY "@GEMROOT:Multiplayer@")
set(template_dir ${multiplayer_gem_root}/Code/Include/Multiplayer/AutoGen)
set(FILES
    ${template_dir}/AutoComponent_Common.jinja
    ${template_dir}/AutoComponent_Header.jinja
    ${template_dir}/AutoComponent_Source.jinja
    ${template_dir}/AutoComponentTypes_Header.jinja
    ${template_dir}/AutoComponentTypes_Source.jinja
    Source/AutoGen/CourtInputComponent.AutoComponent.xml
    Source/CourtInputComponent.h
    Source/CourtInputComponent.cpp
    Source/CourtInputController.h
    Source/CourtInputController.cpp
    Source/CourtSpawner.h
    Source/CourtClock.h
    Source/CourtLocalStart.h
    Source/CourtImpairment.h
    Source/SessionModule.cpp
)
