/**
 * @file startup_stm32h743.s
 * @brief A.B.S.O.L.U.T.E. Military Modules - Startup Code
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET
 * @target STM32H743 (ARM Cortex-M7 @ 480 MHz)
 * @date 2026-05-15
 *
 * ARCHITECTURE:
 *   This is the FIRST code executed when STM32H743 powers on.
 *   It sets up the initial stack, vector table, and calls SystemInit().
 *
 * EXECUTION FLOW:
 *   1. Processor reset → fetch initial SP from address 0x00000000
 *   2. Fetch Reset_Handler address from 0x00000004
 *   3. Jump to Reset_Handler
 *   4. Reset_Handler:
 *      a. Set MSP (Main Stack Pointer)
 *      b. Call SystemInit() (clock configuration)
 *      c. *** CALL PUF_EarlyExtract() *** ← CRITICAL: BEFORE SRAM INIT!
 *      d. Copy .data section from FLASH to SRAM
 *      e. Zero .bss section in SRAM
 *      f. Call main()
 *
 * VECTOR TABLE:
 *   The vector table contains interrupt handler addresses.
 *   It MUST be placed at the start of FLASH (0x08000000).
 *   Size: 118 vectors × 4 bytes = 472 bytes
 *
 * MEMORY LAYOUT:
 *   FLASH: 0x08000000 - 0x081FFFFF (2 MB)
 *   SRAM1: 0x20000000 - 0x2001FFFF (128 KB)
 *   SRAM2: 0x20020000 - 0x2007FFFF (384 KB)
 *   SRAM3: 0x30000000 - 0x3000FFFF (64 KB)
 *
 * REFERENCE:
 *   - ARM Cortex-M7 Technical Reference Manual
 *   - STM32H743 Reference Manual (RM0433)
 *   - STM32H743 Datasheet (DS12114)
 */

    .syntax unified
    .cpu cortex-m7
    .fpu softvfp
    .thumb

/* ── Global Constants ─────────────────────────────────────────────────────── */

/**
 * Stack Size: 8 KB
 * 
 * The stack is used for:
 *   - Local variables
 *   - Function call frames
 *   - Interrupt contexts
 *   - Nested function calls
 * 
 * 8 KB is sufficient for:
 *   - Deep call stacks (10+ levels)
 *   - Large local arrays
 *   - Interrupt nesting
 * 
 * For reference:
 *   - Default ARM stack is often 2 KB (too small!)
 *   - RTOS tasks typically use 1-4 KB each
 *   - We use 8 KB for safety margin
 */
.equ Stack_Size, 0x2000

/**
 * Heap Size: 4 KB
 * 
 * The heap is used for:
 *   - malloc() / free()
 *   - new / delete (C++)
 *   - Dynamic memory allocation
 * 
 * Note: In embedded systems, we try to AVOID dynamic allocation.
 * This is just a safety net for library functions that require it.
 * 
 * For reference:
 *   - Default ARM heap is often 0 (no heap!)
 *   - We use 4 KB as minimum safety net
 */
.equ Heap_Size, 0x1000

/* ── Section Declarations ─────────────────────────────────────────────────── */

/**
 * .stack section - Main stack allocation
 * 
 * This allocates 8 KB of stack space in SRAM.
 * The stack grows DOWNWARD (from high address to low address).
 * Initial SP points to the TOP of the stack.
 */
    .section .stack
    .align 3
#ifdef __STACK_SIZE
    .equ Stack_Size, __STACK_SIZE
#endif
    .globl __stack_top
    .globl __stack_limit
__stack_limit:
    .space Stack_Size
__stack_top:

/**
 * .heap section - Dynamic memory allocation
 * 
 * This allocates 4 KB of heap space in SRAM.
 * The heap grows UPWARD (from low address to high address).
 */
    .section .heap
    .align 3
#ifdef __HEAP_SIZE
    .equ Heap_Size, __HEAP_SIZE
#endif
    .globl __heap_base
    .globl __heap_limit
__heap_base:
    .space Heap_Size
__heap_limit:

/* ── Vector Table ─────────────────────────────────────────────────────────── */

/**
 * Vector Table Section
 * 
 * This MUST be placed at the very beginning of FLASH (0x08000000).
 * The processor fetches SP and PC from here on reset.
 * 
 * Structure:
 *   Offset 0x00: Initial Main Stack Pointer (MSP)
 *   Offset 0x04: Reset Handler address
 *   Offset 0x08: NMI Handler address
 *   Offset 0x0C: HardFault Handler address
 *   ... (118 total vectors)
 * 
 * Reference: STM32H743 Reference Manual, Section 5.2
 */
    .section .isr_vector, "a", %progbits
    .type g_pfnVectors, %object
    .size g_pfnVectors, .-g_pfnVectors

g_pfnVectors:
    /* Initial Stack Pointer - points to top of stack */
    .word __stack_top

    /* Core Exceptions (Cortex-M7) */
    .word Reset_Handler              /* 0x0004: Reset */
    .word NMI_Handler                /* 0x0008: Non-Maskable Interrupt */
    .word HardFault_Handler          /* 0x000C: Hard Fault */
    .word MemManage_Handler          /* 0x0010: Memory Management Fault */
    .word BusFault_Handler           /* 0x0014: Bus Fault */
    .word UsageFault_Handler         /* 0x0018: Usage Fault */
    .word 0                          /* 0x001C: Reserved */
    .word 0                          /* 0x0020: Reserved */
    .word 0                          /* 0x0024: Reserved */
    .word 0                          /* 0x0028: Reserved */
    .word SVC_Handler                /* 0x002C: SVCall */
    .word DebugMon_Handler           /* 0x0030: Debug Monitor */
    .word 0                          /* 0x0034: Reserved */
    .word PendSV_Handler             /* 0x0038: PendSV */
    .word SysTick_Handler            /* 0x003C: System Tick Timer */

    /* External Interrupts (STM32H743) - First 32 shown, rest follow */
    .word WWDG_IRQHandler            /* 0x0040: Window WatchDog */
    .word PVD_AVD_IRQHandler         /* 0x0044: PVD/AVD through EXTI */
    .word TAMP_STAMP_IRQHandler      /* 0x0048: Tamper and TimeStamp */
    .word RTC_WKUP_IRQHandler        /* 0x004C: RTC Wakeup */
    .word FLASH_IRQHandler           /* 0x0050: FLASH */
    .word RCC_IRQHandler             /* 0x0054: RCC */
    .word EXTI0_IRQHandler           /* 0x0058: EXTI Line0 */
    .word EXTI1_IRQHandler           /* 0x005C: EXTI Line1 */
    .word EXTI2_IRQHandler           /* 0x0060: EXTI Line2 */
    .word EXTI3_IRQHandler           /* 0x0064: EXTI Line3 */
    .word EXTI4_IRQHandler           /* 0x0068: EXTI Line4 */
    .word DMA1_Stream0_IRQHandler    /* 0x006C: DMA1 Stream 0 */
    .word DMA1_Stream1_IRQHandler    /* 0x0070: DMA1 Stream 1 */
    .word DMA1_Stream2_IRQHandler    /* 0x0074: DMA1 Stream 2 */
    .word DMA1_Stream3_IRQHandler    /* 0x0078: DMA1 Stream 3 */
    .word DMA1_Stream4_IRQHandler    /* 0x007C: DMA1 Stream 4 */
    .word DMA1_Stream5_IRQHandler    /* 0x0080: DMA1 Stream 5 */
    .word DMA1_Stream6_IRQHandler    /* 0x0084: DMA1 Stream 6 */
    .word ADC_IRQHandler             /* 0x0088: ADC1, ADC2 */
    .word FDCAN1_IT0_IRQHandler      /* 0x008C: FDCAN1 interrupt 0 */
    .word FDCAN2_IT0_IRQHandler      /* 0x0090: FDCAN2 interrupt 0 */
    .word FDCAN1_IT1_IRQHandler      /* 0x0094: FDCAN1 interrupt 1 */
    .word FDCAN2_IT1_IRQHandler      /* 0x0098: FDCAN2 interrupt 1 */
    .word EXTI9_5_IRQHandler         /* 0x009C: EXTI Line5 to Line9 */
    .word TIM1_BRK_IRQHandler        /* 0x00A0: TIM1 Break */
    .word TIM1_UP_TIM10_IRQHandler   /* 0x00A4: TIM1 Update and TIM10 */
    .word TIM1_TRG_COM_IRQHandler    /* 0x00A8: TIM1 Trigger and Commutation */
    .word TIM1_CC_IRQHandler         /* 0x00AC: TIM1 Capture Compare */
    .word TIM2_IRQHandler            /* 0x00B0: TIM2 */
    .word TIM3_IRQHandler            /* 0x00B4: TIM3 */
    .word TIM4_IRQHandler            /* 0x00B8: TIM4 */
    .word I2C1_EV_IRQHandler         /* 0x00BC: I2C1 Event */
    .word I2C1_ER_IRQHandler         /* 0x00C0: I2C1 Error */
    .word I2C2_EV_IRQHandler         /* 0x00C4: I2C2 Event */
    .word I2C2_ER_IRQHandler         /* 0x00C8: I2C2 Error */
    .word SPI1_IRQHandler            /* 0x00CC: SPI1 */
    .word SPI2_IRQHandler            /* 0x00D0: SPI2 */
    .word USART1_IRQHandler          /* 0x00D4: USART1 */
    .word USART2_IRQHandler          /* 0x00D8: USART2 */
    .word USART3_IRQHandler          /* 0x00DC: USART3 */
    .word EXTI15_10_IRQHandler       /* 0x00E0: EXTI Line10 to Line15 */
    .word RTC_Alarm_IRQHandler       /* 0x00E4: RTC Alarm (A and B) */
    .word 0                          /* 0x00E8: Reserved */
    .word TIM8_BRK_TIM12_IRQHandler  /* 0x00EC: TIM8 Break and TIM12 */
    .word TIM8_UP_TIM13_IRQHandler   /* 0x00F0: TIM8 Update and TIM13 */
    .word TIM8_TRG_COM_TIM14_IRQHandler /* 0x00F4: TIM8 Trigger/Commutation and TIM14 */
    .word TIM8_CC_IRQHandler         /* 0x00F8: TIM8 Capture Compare */
    .word DMA1_Stream7_IRQHandler    /* 0x00FC: DMA1 Stream7 */
    .word FMC_IRQHandler             /* 0x0100: FMC */
    .word SDMMC1_IRQHandler          /* 0x0104: SDMMC1 */
    .word TIM5_IRQHandler            /* 0x0108: TIM5 */
    .word SPI3_IRQHandler            /* 0x010C: SPI3 */
    .word UART4_IRQHandler           /* 0x0110: UART4 */
    .word UART5_IRQHandler           /* 0x0114: UART5 */
    .word TIM6_DAC_IRQHandler        /* 0x0118: TIM6 and DAC1&2 underrun errors */
    .word TIM7_IRQHandler            /* 0x011C: TIM7 */
    .word DMA2_Stream0_IRQHandler    /* 0x0120: DMA2 Stream0 */
    .word DMA2_Stream1_IRQHandler    /* 0x0124: DMA2 Stream1 */
    .word DMA2_Stream2_IRQHandler    /* 0x0128: DMA2 Stream2 */
    .word DMA2_Stream3_IRQHandler    /* 0x012C: DMA2 Stream3 */
    .word DMA2_Stream4_IRQHandler    /* 0x0130: DMA2 Stream4 */
    .word ETH_IRQHandler             /* 0x0134: Ethernet */
    .word ETH_WKUP_IRQHandler        /* 0x0138: Ethernet Wakeup through EXTI */
    .word 0                          /* 0x013C: Reserved */
    .word 0                          /* 0x0140: Reserved */
    .word DMA2_Stream5_IRQHandler    /* 0x0144: DMA2 Stream5 */
    .word DMA2_Stream6_IRQHandler    /* 0x0148: DMA2 Stream6 */
    .word DMA2_Stream7_IRQHandler    /* 0x014C: DMA2 Stream7 */
    .word USART6_IRQHandler          /* 0x0150: USART6 */
    .word I2C3_EV_IRQHandler         /* 0x0154: I2C3 event */
    .word I2C3_ER_IRQHandler         /* 0x0158: I2C3 error */
    .word OTG_HS_EP1_OUT_IRQHandler  /* 0x015C: USB OTG HS End Point 1 Out */
    .word OTG_HS_EP1_IN_IRQHandler   /* 0x0160: USB OTG HS End Point 1 In */
    .word OTG_HS_WKUP_IRQHandler     /* 0x0164: USB OTG HS Wakeup through EXTI */
    .word OTG_HS_IRQHandler          /* 0x0168: USB OTG HS */
    .word DCMI_PSSI_IRQHandler       /* 0x016C: DCMI, PSSI */
    .word CRYP_IRQHandler            /* 0x0170: CRYP */
    .word HASH_RNG_IRQHandler        /* 0x0174: Hash and Rng */
    .word FPU_IRQHandler             /* 0x0178: FPU */
    .word UART7_IRQHandler           /* 0x017C: UART7 */
    .word UART8_IRQHandler           /* 0x0180: UART8 */
    .word SPI4_IRQHandler            /* 0x0184: SPI4 */
    .word SPI5_IRQHandler            /* 0x0188: SPI5 */
    .word SPI6_IRQHandler            /* 0x018C: SPI6 */
    .word SAI1_IRQHandler            /* 0x0190: SAI1 */
    .word LTDC_IRQHandler            /* 0x0194: LTDC */
    .word LTDC_ER_IRQHandler         /* 0x0198: LTDC error */
    .word DMA2D_IRQHandler           /* 0x019C: DMA2D */
    /* ... (remaining vectors would continue) */

/* ── Default Handlers ─────────────────────────────────────────────────────── */

/**
 * Weak Default Handlers
 * 
 * These are "weak" symbols - they can be overridden by strong definitions
 * in user code. If user doesn't define a handler, this default is used.
 * 
 * Default behavior: Infinite loop (catches unhandled interrupts)
 */
    .section .text.Reset_Handler
    .weak Reset_Handler
    .type Reset_Handler, %function

/**
 * @brief Reset Handler - Entry point after processor reset
 * 
 * This is the FIRST C/C++ code that runs on the processor.
 * It performs critical initialization before main() can be called.
 * 
 * Sequence:
 *   1. Set Main Stack Pointer (MSP)
 *   2. Call SystemInit() (clock configuration, FPU enable)
 *   3. Copy .data section from FLASH to SRAM
 *   4. Zero .bss section in SRAM
 *   5. Call main()
 * 
 * Reference: ARM Cortex-M7 TRM, Section B1.6 (Reset behavior)
 */
Reset_Handler:
    /*
     * Step 1: Set Main Stack Pointer
     * 
     * The stack pointer is already set by hardware from vector table,
     * but we set it explicitly for clarity and debugging.
     */
    ldr sp, =__stack_top

    /*
     * Step 2: Call SystemInit()
     * 
     * SystemInit() is defined in hardware_init.c and configures:
     *   - System clock to 480 MHz
     *   - FLASH latency
     *   - Voltage scaling (VOS0)
     *   - FPU enable (if applicable)
     * 
     * This MUST be called before main() because:
     *   - main() expects 480 MHz clock
     *   - Delay loops depend on SystemCoreClock
     *   - Peripherals need correct clock configuration
     */
    bl SystemInit

    /*
     * Step 3: *** CRITICAL: Early PUF Extraction ***
     * 
     * PUF (Physically Unclonable Function) MUST be extracted NOW,
     * BEFORE .data/.bss initialization destroys SRAM entropy!
     * 
     * PUF_EarlyExtract():
     *   1. Reads 256 bytes from SRAM1 @ 0x20000000 (power-on random state)
     *   2. Computes SHA-256 hash to extract 256-bit unique seed
     *   3. Stores seed in RTC backup registers (persistent across power cycles)
     * 
     * WHY HERE?
     *   - Step 4 (.data copy) will OVERWRITE SRAM with FLASH data
     *   - Step 5 (.bss zero) will ZERO remaining SRAM
     *   - After Step 5, PUF entropy is PERMANENTLY LOST
     * 
     * SECURITY:
     *   - Each STM32H743 chip has unique SRAM manufacturing variations
     *   - This creates physically unclonable hardware identity
     *   - RTC backup registers are VBAT-powered (survive power cycles)
     * 
     * If PUF extraction fails:
     *   - Check is NOT performed here (no .data/.bss available yet)
     *   - Application code in main() will verify PUF availability
     *   - System can halt or fallback to safe mode if PUF missing
     * 
     * Reference: puf_early_extract.c
     */
    bl PUF_EarlyExtract

    /*
     * Step 4: Copy .data section from FLASH to SRAM
     * 
     * The .data section contains initialized global/static variables.
     * In the ELF file, it's stored in FLASH (non-volatile).
     * At runtime, it MUST be copied to SRAM (volatile, but writable).
     * 
     * Layout:
     *   _sidata: Start address in FLASH (read-only)
     *   _sdata:  Start address in SRAM (read-write)
     *   _edata:  End address in SRAM (read-write)
     * 
     * Process:
     *   for (dest = _sdata; dest < _edata; dest++, src++) {
     *       *dest = *src;
     *   }
     */
    ldr r0, =_sdata
    ldr r1, =_edata
    ldr r2, =_sidata
    movs r3, #0
    b LoopCopyDataInit

CopyDataInit:
    ldr r4, [r2, r3]
    str r4, [r0, r3]
    adds r3, r3, #4

LoopCopyDataInit:
    adds r4, r0, r3
    cmp r4, r1
    bcc CopyDataInit

    /*
     * Step 5: Zero .bss section in SRAM
     * 
     * The .bss section contains uninitialized global/static variables.
     * According to C standard, they MUST be initialized to zero.
     * 
     * Layout:
     *   _sbss: Start address in SRAM
     *   _ebss: End address in SRAM
     * 
     * Process:
     *   for (dest = _sbss; dest < _ebss; dest++) {
     *       *dest = 0;
     *   }
     */
    ldr r2, =_sbss
    ldr r4, =_ebss
    movs r3, #0
    b LoopFillZerobss

FillZerobss:
    str r3, [r2]
    adds r2, r2, #4

LoopFillZerobss:
    cmp r2, r4
    bcc FillZerobss

    /*
     * Step 6: Call main()
     * 
     * Now that .data is copied and .bss is zeroed, we can call main().
     * This transfers control to the C/C++ application code.
     * 
     * If main() returns, we enter an infinite loop (should never happen).
     */
    bl main

    /*
     * Step 6: Infinite loop (if main() returns)
     * 
     * main() should NEVER return in embedded systems.
     * If it does, we catch it here to prevent undefined behavior.
     */
    b .

    .size Reset_Handler, .-Reset_Handler

/* ── Weak Handler Definitions ─────────────────────────────────────────────── */

/**
 * Default Exception Handlers
 * 
 * These are weak symbols that can be overridden by user code.
 * If not overridden, they will catch the exception and loop forever.
 */
    .section .text.Default_Handler, "ax", %progbits
Default_Handler:
Infinite_Loop:
    b Infinite_Loop
    .size Default_Handler, .-Default_Handler

/* Define all handlers as weak aliases to Default_Handler */
    .weak NMI_Handler
    .thumb_set NMI_Handler, Default_Handler

    .weak HardFault_Handler
    .thumb_set HardFault_Handler, Default_Handler

    .weak MemManage_Handler
    .thumb_set MemManage_Handler, Default_Handler

    .weak BusFault_Handler
    .thumb_set BusFault_Handler, Default_Handler

    .weak UsageFault_Handler
    .thumb_set UsageFault_Handler, Default_Handler

    .weak SVC_Handler
    .thumb_set SVC_Handler, Default_Handler

    .weak DebugMon_Handler
    .thumb_set DebugMon_Handler, Default_Handler

    .weak PendSV_Handler
    .thumb_set PendSV_Handler, Default_Handler

    .weak SysTick_Handler
    .thumb_set SysTick_Handler, Default_Handler

    .weak WWDG_IRQHandler
    .thumb_set WWDG_IRQHandler, Default_Handler

    .weak PVD_AVD_IRQHandler
    .thumb_set PVD_AVD_IRQHandler, Default_Handler

    .weak TAMP_STAMP_IRQHandler
    .thumb_set TAMP_STAMP_IRQHandler, Default_Handler

    .weak RTC_WKUP_IRQHandler
    .thumb_set RTC_WKUP_IRQHandler, Default_Handler

    .weak FLASH_IRQHandler
    .thumb_set FLASH_IRQHandler, Default_Handler

    .weak RCC_IRQHandler
    .thumb_set RCC_IRQHandler, Default_Handler

    .weak EXTI0_IRQHandler
    .thumb_set EXTI0_IRQHandler, Default_Handler

    .weak EXTI1_IRQHandler
    .thumb_set EXTI1_IRQHandler, Default_Handler

    .weak EXTI2_IRQHandler
    .thumb_set EXTI2_IRQHandler, Default_Handler

    .weak EXTI3_IRQHandler
    .thumb_set EXTI3_IRQHandler, Default_Handler

    .weak EXTI4_IRQHandler
    .thumb_set EXTI4_IRQHandler, Default_Handler

    .weak DMA1_Stream0_IRQHandler
    .thumb_set DMA1_Stream0_IRQHandler, Default_Handler

    .weak DMA1_Stream1_IRQHandler
    .thumb_set DMA1_Stream1_IRQHandler, Default_Handler

    .weak DMA1_Stream2_IRQHandler
    .thumb_set DMA1_Stream2_IRQHandler, Default_Handler

    .weak DMA1_Stream3_IRQHandler
    .thumb_set DMA1_Stream3_IRQHandler, Default_Handler

    .weak DMA1_Stream4_IRQHandler
    .thumb_set DMA1_Stream4_IRQHandler, Default_Handler

    .weak DMA1_Stream5_IRQHandler
    .thumb_set DMA1_Stream5_IRQHandler, Default_Handler

    .weak DMA1_Stream6_IRQHandler
    .thumb_set DMA1_Stream6_IRQHandler, Default_Handler

    .weak ADC_IRQHandler
    .thumb_set ADC_IRQHandler, Default_Handler

    .weak FDCAN1_IT0_IRQHandler
    .thumb_set FDCAN1_IT0_IRQHandler, Default_Handler

    .weak FDCAN2_IT0_IRQHandler
    .thumb_set FDCAN2_IT0_IRQHandler, Default_Handler

    .weak FDCAN1_IT1_IRQHandler
    .thumb_set FDCAN1_IT1_IRQHandler, Default_Handler

    .weak FDCAN2_IT1_IRQHandler
    .thumb_set FDCAN2_IT1_IRQHandler, Default_Handler

    .weak EXTI9_5_IRQHandler
    .thumb_set EXTI9_5_IRQHandler, Default_Handler

    .weak TIM1_BRK_IRQHandler
    .thumb_set TIM1_BRK_IRQHandler, Default_Handler

    .weak TIM1_UP_TIM10_IRQHandler
    .thumb_set TIM1_UP_TIM10_IRQHandler, Default_Handler

    .weak TIM1_TRG_COM_IRQHandler
    .thumb_set TIM1_TRG_COM_IRQHandler, Default_Handler

    .weak TIM1_CC_IRQHandler
    .thumb_set TIM1_CC_IRQHandler, Default_Handler

    .weak TIM2_IRQHandler
    .thumb_set TIM2_IRQHandler, Default_Handler

    .weak TIM3_IRQHandler
    .thumb_set TIM3_IRQHandler, Default_Handler

    .weak TIM4_IRQHandler
    .thumb_set TIM4_IRQHandler, Default_Handler

    .weak I2C1_EV_IRQHandler
    .thumb_set I2C1_EV_IRQHandler, Default_Handler

    .weak I2C1_ER_IRQHandler
    .thumb_set I2C1_ER_IRQHandler, Default_Handler

    .weak I2C2_EV_IRQHandler
    .thumb_set I2C2_EV_IRQHandler, Default_Handler

    .weak I2C2_ER_IRQHandler
    .thumb_set I2C2_ER_IRQHandler, Default_Handler

    .weak SPI1_IRQHandler
    .thumb_set SPI1_IRQHandler, Default_Handler

    .weak SPI2_IRQHandler
    .thumb_set SPI2_IRQHandler, Default_Handler

    .weak USART1_IRQHandler
    .thumb_set USART1_IRQHandler, Default_Handler

    .weak USART2_IRQHandler
    .thumb_set USART2_IRQHandler, Default_Handler

    .weak USART3_IRQHandler
    .thumb_set USART3_IRQHandler, Default_Handler

    .weak EXTI15_10_IRQHandler
    .thumb_set EXTI15_10_IRQHandler, Default_Handler

    .weak RTC_Alarm_IRQHandler
    .thumb_set RTC_Alarm_IRQHandler, Default_Handler

    .weak TIM8_BRK_TIM12_IRQHandler
    .thumb_set TIM8_BRK_TIM12_IRQHandler, Default_Handler

    .weak TIM8_UP_TIM13_IRQHandler
    .thumb_set TIM8_UP_TIM13_IRQHandler, Default_Handler

    .weak TIM8_TRG_COM_TIM14_IRQHandler
    .thumb_set TIM8_TRG_COM_TIM14_IRQHandler, Default_Handler

    .weak TIM8_CC_IRQHandler
    .thumb_set TIM8_CC_IRQHandler, Default_Handler

    .weak DMA1_Stream7_IRQHandler
    .thumb_set DMA1_Stream7_IRQHandler, Default_Handler

    .weak FMC_IRQHandler
    .thumb_set FMC_IRQHandler, Default_Handler

    .weak SDMMC1_IRQHandler
    .thumb_set SDMMC1_IRQHandler, Default_Handler

    .weak TIM5_IRQHandler
    .thumb_set TIM5_IRQHandler, Default_Handler

    .weak SPI3_IRQHandler
    .thumb_set SPI3_IRQHandler, Default_Handler

    .weak UART4_IRQHandler
    .thumb_set UART4_IRQHandler, Default_Handler

    .weak UART5_IRQHandler
    .thumb_set UART5_IRQHandler, Default_Handler

    .weak TIM6_DAC_IRQHandler
    .thumb_set TIM6_DAC_IRQHandler, Default_Handler

    .weak TIM7_IRQHandler
    .thumb_set TIM7_IRQHandler, Default_Handler

    .weak DMA2_Stream0_IRQHandler
    .thumb_set DMA2_Stream0_IRQHandler, Default_Handler

    .weak DMA2_Stream1_IRQHandler
    .thumb_set DMA2_Stream1_IRQHandler, Default_Handler

    .weak DMA2_Stream2_IRQHandler
    .thumb_set DMA2_Stream2_IRQHandler, Default_Handler

    .weak DMA2_Stream3_IRQHandler
    .thumb_set DMA2_Stream3_IRQHandler, Default_Handler

    .weak DMA2_Stream4_IRQHandler
    .thumb_set DMA2_Stream4_IRQHandler, Default_Handler

    .weak ETH_IRQHandler
    .thumb_set ETH_IRQHandler, Default_Handler

    .weak ETH_WKUP_IRQHandler
    .thumb_set ETH_WKUP_IRQHandler, Default_Handler

    .weak DMA2_Stream5_IRQHandler
    .thumb_set DMA2_Stream5_IRQHandler, Default_Handler

    .weak DMA2_Stream6_IRQHandler
    .thumb_set DMA2_Stream6_IRQHandler, Default_Handler

    .weak DMA2_Stream7_IRQHandler
    .thumb_set DMA2_Stream7_IRQHandler, Default_Handler

    .weak USART6_IRQHandler
    .thumb_set USART6_IRQHandler, Default_Handler

    .weak I2C3_EV_IRQHandler
    .thumb_set I2C3_EV_IRQHandler, Default_Handler

    .weak I2C3_ER_IRQHandler
    .thumb_set I2C3_ER_IRQHandler, Default_Handler

    .weak OTG_HS_EP1_OUT_IRQHandler
    .thumb_set OTG_HS_EP1_OUT_IRQHandler, Default_Handler

    .weak OTG_HS_EP1_IN_IRQHandler
    .thumb_set OTG_HS_EP1_IN_IRQHandler, Default_Handler

    .weak OTG_HS_WKUP_IRQHandler
    .thumb_set OTG_HS_WKUP_IRQHandler, Default_Handler

    .weak OTG_HS_IRQHandler
    .thumb_set OTG_HS_IRQHandler, Default_Handler

    .weak DCMI_PSSI_IRQHandler
    .thumb_set DCMI_PSSI_IRQHandler, Default_Handler

    .weak CRYP_IRQHandler
    .thumb_set CRYP_IRQHandler, Default_Handler

    .weak HASH_RNG_IRQHandler
    .thumb_set HASH_RNG_IRQHandler, Default_Handler

    .weak FPU_IRQHandler
    .thumb_set FPU_IRQHandler, Default_Handler

    .weak UART7_IRQHandler
    .thumb_set UART7_IRQHandler, Default_Handler

    .weak UART8_IRQHandler
    .thumb_set UART8_IRQHandler, Default_Handler

    .weak SPI4_IRQHandler
    .thumb_set SPI4_IRQHandler, Default_Handler

    .weak SPI5_IRQHandler
    .thumb_set SPI5_IRQHandler, Default_Handler

    .weak SPI6_IRQHandler
    .thumb_set SPI6_IRQHandler, Default_Handler

    .weak SAI1_IRQHandler
    .thumb_set SAI1_IRQHandler, Default_Handler

    .weak LTDC_IRQHandler
    .thumb_set LTDC_IRQHandler, Default_Handler

    .weak LTDC_ER_IRQHandler
    .thumb_set LTDC_ER_IRQHandler, Default_Handler

    .weak DMA2D_IRQHandler
    .thumb_set DMA2D_IRQHandler, Default_Handler

/* ── End of Startup Code ──────────────────────────────────────────────────── */
