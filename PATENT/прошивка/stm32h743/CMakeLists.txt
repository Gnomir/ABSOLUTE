cmake_minimum_required(VERSION 3.20)

# Project Configuration
project(
    A.B.S.O.L.U.T.E_Military_Modules
    VERSION 1.0.0
    DESCRIPTION "IFF & Frequency Hopping Modules for STM32H743"
    LANGUAGES C ASM
)

# Build Mode Selection (SIMULATION vs PRODUCTION)
# SIMULATION: Build for host machine (x86_64) - testing without hardware
# PRODUCTION: Build for STM32H743 (ARM Cortex-M7) - requires ARM toolchain
if(NOT DEFINED BUILD_MODE)
    set(BUILD_MODE "SIMULATION" CACHE STRING "Build mode: SIMULATION or PRODUCTION")
endif()

if(BUILD_MODE STREQUAL "PRODUCTION")
    add_compile_definitions(STM32H743_PRODUCTION)
    message(STATUS "Build Mode: PRODUCTION (STM32H743 hardware)")
else()
    add_compile_definitions(SIMULATION_MODE)
    message(STATUS "Build Mode: SIMULATION (host machine)")
endif()

# C Standard
set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)

# Compiler Flags
set(CMAKE_C_FLAGS "${CMAKE_C_FLAGS} -Wall -Wextra -Wpedantic")
set(CMAKE_C_FLAGS_DEBUG "-g -O0 -DDEBUG")
set(CMAKE_C_FLAGS_RELEASE "-O3 -DNDEBUG")

# Include Directories
include_directories(
    ${PROJECT_SOURCE_DIR}
)

# Source Files
set(SOURCES
    main.c
    military_modules.c
    hardware_init.c
    puf_early_extract.c
    system_clock.c
    thermal_monitor.c
    startup_stm32h743.s
)

# Header Files
set(HEADERS
    military_modules.h
    hardware_init.h
    puf_early_extract.h
    system_clock.h
    thermal_monitor.h
)

# Executable
add_executable(${PROJECT_NAME} ${SOURCES} ${HEADERS})

# Production Test Executable
if(BUILD_MODE STREQUAL "PRODUCTION")
    add_executable(${PROJECT_NAME}_puf_tests
        test_puf_production.c
        military_modules.c
        hardware_init.c
        puf_early_extract.c
        startup_stm32h743.s
    )
    target_include_directories(${PROJECT_NAME}_puf_tests PRIVATE ${PROJECT_SOURCE_DIR})
    set_target_properties(${PROJECT_NAME}_puf_tests PROPERTIES
        SUFFIX "_puf_tests.elf"
    )
endif()

# Production-Specific Configuration
if(BUILD_MODE STREQUAL "PRODUCTION")
    # ARM Cortex-M7 specific flags
    set(CMAKE_C_FLAGS "${CMAKE_C_FLAGS} -mcpu=cortex-m7 -mthumb -mfpu=fpv5-d16 -mfloat-abi=hard")
    set(CMAKE_ASM_FLAGS "${CMAKE_ASM_FLAGS} -mcpu=cortex-m7 -mthumb")
    
    # Linker script
    set(LINKER_SCRIPT ${PROJECT_SOURCE_DIR}/STM32H743VITx_FLASH.ld)
    set(CMAKE_EXE_LINKER_FLAGS "-T${LINKER_SCRIPT} -Wl,-Map=${PROJECT_NAME}.map")
    
    # Post-build: Generate binary file
    add_custom_command(TARGET ${PROJECT_NAME} POST_BUILD
        COMMAND ${CMAKE_OBJCOPY} -O binary ${PROJECT_NAME} ${PROJECT_NAME}.bin
        COMMENT "Generating binary file for flashing"
    )
endif()

# Link Math Library
if(BUILD_MODE STREQUAL "SIMULATION")
    target_link_libraries(${PROJECT_NAME} m)
endif()

# Build Type
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()

# Output Directory
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY ${PROJECT_SOURCE_DIR}/build)

# Print Configuration
message(STATUS "==================================================")
message(STATUS "A.B.S.O.L.U.T.E. Military Modules")
message(STATUS "==================================================")
message(STATUS "Build Type: ${CMAKE_BUILD_TYPE}")
message(STATUS "Build Mode: ${BUILD_MODE}")
message(STATUS "C Compiler: ${CMAKE_C_COMPILER}")
message(STATUS "C Standard: ${CMAKE_C_STANDARD}")
if(BUILD_MODE STREQUAL "PRODUCTION")
    message(STATUS "Linker Script: ${LINKER_SCRIPT}")
    message(STATUS "Target MCU: STM32H743VITx")
    message(STATUS "Flash: 2 MB, SRAM: 576 KB")
endif()
message(STATUS "==================================================")
