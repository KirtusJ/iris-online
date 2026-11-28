foreach(variant IN ITEMS Client Server Unified)
    if(variant STREQUAL "Unified")
        set(module IrisSession)
        set(network_module Multiplayer)
    else()
        set(module IrisSession.${variant})
        set(network_module Multiplayer.${variant})
    endif()
    ly_add_target(
        NAME ${module} ${PAL_TRAIT_MONOLITHIC_DRIVEN_MODULE_TYPE}
        NAMESPACE Gem
        FILES_CMAKE files.cmake
        INCLUDE_DIRECTORIES PRIVATE .
        BUILD_DEPENDENCIES PUBLIC Gem::${network_module} PRIVATE Gem::Multiplayer.${variant}.Static AZ::AzFramework
        AUTOGEN_RULES
            *.AutoComponent.xml,AutoComponent_Header.jinja,$path/$fileprefix.AutoComponent.h
            *.AutoComponent.xml,AutoComponent_Source.jinja,$path/$fileprefix.AutoComponent.cpp
            *.AutoComponent.xml,AutoComponentTypes_Header.jinja,$path/AutoComponentTypes.h
            *.AutoComponent.xml,AutoComponentTypes_Source.jinja,$path/AutoComponentTypes.cpp
    )
    if(NOT variant STREQUAL "Server")
        target_link_libraries(${module} PRIVATE Gem::Atom_Feature_Common.Public)
    endif()
endforeach()
ly_create_alias(NAME IrisSession.Builders NAMESPACE Gem TARGETS Gem::IrisSession)
ly_create_alias(NAME IrisSession.Tools NAMESPACE Gem TARGETS Gem::IrisSession)
ly_create_alias(NAME IrisSession.Clients NAMESPACE Gem TARGETS Gem::IrisSession.Client)
ly_create_alias(NAME IrisSession.Servers NAMESPACE Gem TARGETS Gem::IrisSession.Server)
ly_create_alias(NAME IrisSession.Unified NAMESPACE Gem TARGETS Gem::IrisSession)
