cmake_minimum_required(VERSION 3.16)
if(NOT DEFINED ENV{ESP_MATTER_PATH})
    message(FATAL_ERROR "Source tools/env.sh first")
endif()
set(ESP_MATTER_PATH $ENV{ESP_MATTER_PATH})
set(MATTER_SDK_PATH ${ESP_MATTER_PATH}/connectedhomeip/connectedhomeip)

# The pinned SDK can lose a session slot for good when Wi-Fi drops during a
# handshake. With every slot lost the bridge answers nobody until it reboots.
file(READ "${MATTER_SDK_PATH}/src/protocols/secure_channel/PairingSession.h" PAIRING_SESSION)
if(NOT PAIRING_SESSION MATCHES "ExchangeHolder")
    message(FATAL_ERROR "The SDK is missing a fix this firmware needs. Run tools/patch-sdk.sh")
endif()

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
set(EXTRA_COMPONENT_DIRS "${MATTER_SDK_PATH}/config/esp32/components"
                         "${ESP_MATTER_PATH}/components")
project(bj_led_matter_bridge)
idf_build_set_property(CXX_COMPILE_OPTIONS
                       "-std=gnu++17;-Os;-DCHIP_HAVE_CONFIG_H;-Wno-overloaded-virtual" APPEND)
idf_build_set_property(C_COMPILE_OPTIONS "-Os" APPEND)
