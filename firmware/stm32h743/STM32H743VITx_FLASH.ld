/**
 * @file STM32H743VITx_FLASH.ld
 * @brief A.B.S.O.L.U.T.E. Military Modules - Linker Script
 * @author Mironov Mykhailo Viktorovych
 * @classification ULTRA-SECRET
 * @target STM32H743VITx (2 MB FLASH, 1 MB SRAM)
 * @date 2026-05-15
 *
 * ARCHITECTURE:
 *   This linker script defines the memory layout and section placement
 *   for the STM32H743VITx microcontroller.
 *
 * MEMORY MAP:
 *   FLASH: 0x08000000 - 0x081FFFFF (2 MB)
 *     - Vector table: First 472 bytes
 *     - .text: Code (read-only)
 *     - .rodata: Constants (read-only)
 *     - .data init values: Stored here, copied to SRAM at startup
 *
 *   SRAM1: 0x20000000 - 0x2001FFFF (128 KB)
 *     - .data: Initialized variables (read-write)
 *     - .bss: Uninitialized variables (zeroed at startup)
 *     - Stack: Grows downward from top
 *     - Heap: Grows upward from .bss end
 *
 *   SRAM2: 0x20020000 - 0x2007FFFF (384 KB)
 *     - Available for DMA buffers, large arrays
 *     - NOT used in default configuration
 *
 *   SRAM3: 0x30000000 - 0x3000FFFF (64 KB)
 *     - DTCM (Data Tightly-Coupled Memory)
 *     - Ultra-low latency (1 cycle)
 *     - Available for time-critical code
 *
 * SECTION PLACEMENT:
 *   1. .isr_vector: Vector table @ FLASH start (0x08000000)
 *   2. .text: Code after vector table
 *   3. .rodata: Constants after .text
 *   4. .data: Variables in SRAM1, init values in FLASH
 *   5. .bss: Zero-initialized variables in SRAM1
 *   6. .stack: Stack at SRAM1 top
 *   7. .heap: Heap after .bss
 *
 * REFERENCE:
 *   - ARM GCC Linker Script Documentation
 *   - STM32H743 Reference Manual (RM0433), Section 5
 *   - STM32H743 Datasheet (DS12114), Section 5
 */

/* ── Entry Point ───────────────────────────────────────────────────────────── */

/**
 * Entry Point: Reset_Handler
 * 
 * This is the first function called after processor reset.
 * It's defined in startup_stm32h743.s.
 * 
 * The linker places this address at offset 0x04 in the vector table.
 * On reset, the processor reads this address and jumps to it.
 */
ENTRY(Reset_Handler)

/* ── Memory Regions ────────────────────────────────────────────────────────── */

/**
 * Memory Layout Definition
 * 
 * Syntax:
 *   MEMORY
 *   {
 *     region_name (attributes) : ORIGIN = address, LENGTH = size
 *   }
 * 
 * Attributes:
 *   r = readable
 *   w = writable
 *   x = executable
 *   a = allocatable
 *   i = initialized
 */
MEMORY
{
    /**
     * FLASH Memory
     * 
     * Origin: 0x08000000 (start of FLASH)
     * Length: 2 MB (STM32H743VITx has 2 MB FLASH)
     * Attributes: Readable, Executable (rx)
     * 
     * Usage:
     *   - Vector table (first 472 bytes)
     *   - .text: Code
     *   - .rodata: Read-only data
     *   - .data init values: Copied to SRAM at startup
     * 
     * Reference: Datasheet Section 5.1 (Memory)
     */
    FLASH (rx)  : ORIGIN = 0x08000000, LENGTH = 2048K

    /**
     * SRAM1 Memory
     * 
     * Origin: 0x20000000 (start of SRAM1)
     * Length: 128 KB
     * Attributes: Readable, Writable, Executable (rwx)
     * 
     * Usage:
     *   - .data: Initialized variables
     *   - .bss: Zero-initialized variables
     *   - Stack: Grows downward from top
     *   - Heap: Grows upward from .bss end
     * 
     * Note: Executable attribute allows code execution from SRAM
     * (useful for bootloader updates, but not used here).
     * 
     * Reference: Datasheet Section 5.2 (SRAM)
     */
    SRAM1 (rwx) : ORIGIN = 0x20000000, LENGTH = 128K

    /**
     * SRAM2 Memory (available, not used by default)
     * 
     * Origin: 0x20020000
     * Length: 384 KB
     * Attributes: Readable, Writable (rw)
     * 
     * Usage:
     *   - DMA buffers (DMA can access SRAM2 directly)
     *   - Large arrays (audio buffers, image buffers)
     *   - Not used in default configuration
     */
    SRAM2 (rw)  : ORIGIN = 0x20020000, LENGTH = 384K

    /**
     * SRAM3 / DTCM Memory (available, not used by default)
     * 
     * Origin: 0x30000000
     * Length: 64 KB
     * Attributes: Readable, Writable, Executable (rwx)
     * 
     * Usage:
     *   - DTCM (Data Tightly-Coupled Memory)
     *   - Ultra-low latency (1 cycle access)
     *   - Time-critical variables
     *   - Not used in default configuration
     * 
     * Reference: Reference Manual Section 5.3 (DTCM)
     */
    SRAM3 (rwx) : ORIGIN = 0x30000000, LENGTH = 64K
}

/* ── Section Definitions ───────────────────────────────────────────────────── */

/**
 * Output Sections
 * 
 * Syntax:
 *   .section_name :
 *   {
 *     *(input_sections)
 *   } > region
 * 
 * This places .section_name in the specified memory region.
 */
SECTIONS
{
    /* ── Vector Table ─────────────────────────────────────────────────── */

    /**
     * .isr_vector: Interrupt Vector Table
     * 
     * This MUST be at the very start of FLASH (0x08000000).
     * Size: 118 vectors × 4 bytes = 472 bytes
     * 
     * The vector table contains:
     *   - Initial stack pointer (offset 0x00)
     *   - Reset handler address (offset 0x04)
     *   - Exception handler addresses (offsets 0x08-0x3C)
     *   - Interrupt handler addresses (offsets 0x40+)
     * 
     * Placement:
     *   - Start: 0x08000000 (FLASH origin)
     *   - Region: FLASH
     * 
     * Reference: Reference Manual Section 5.2 (Vector table)
     */
    .isr_vector :
    {
        . = ALIGN(4);              /* Align to 4-byte boundary */
        KEEP(*(.isr_vector))       /* Keep even if unused (critical!) */
        . = ALIGN(4);              /* Align to 4-byte boundary */
    } >FLASH

    /* ── Code Section ─────────────────────────────────────────────────── */

    /**
     * .text: Program Code
     * 
     * Contains all executable code:
     *   - Functions
     *   - Inline functions
     *   - Interrupt handlers
     *   - Startup code
     * 
     * Placement:
     *   - After .isr_vector
     *   - Region: FLASH
     * 
     * Special Sections:
     *   .text.*: Functions from individual source files
     *   .gnu.linkonce.t.*: Template instantiations
     * 
     * Note: With -ffunction-sections, each function is in its own section.
     * This allows the linker to remove unused functions (--gc-sections).
     */
    .text :
    {
        . = ALIGN(4);              /* Align to 4-byte boundary */
        *(.text)                   /* All .text sections */
        *(.text*)                  /* All .text.* sections */
        *(.gnu.linkonce.t.*)       /* Template instantiations */
        *(.glue_7)                 /* ARM/Thumb glue code */
        *(.glue_7t)                /* ARM/Thumb glue code */
        *(.gcc*)                   /* GCC-specific sections */

        /* ARM Exception Handling (C++) */
        *(.ARM.extab*)             /* Exception handling tables */
        *(.ARM.exidx*)             /* Exception index tables */
        . = ALIGN(4);
    } >FLASH

    /**
     * .rodata: Read-Only Data
     * 
     * Contains constant data:
     *   - String literals
     *   - const variables
     *   - Lookup tables
     *   - Configuration constants
     * 
     * Placement:
     *   - After .text
     *   - Region: FLASH
     * 
     * Note: This data is stored in FLASH and accessed directly (no copy to SRAM).
     * Access is slower than SRAM (FLASH has wait states), but saves SRAM space.
     */
    .rodata :
    {
        . = ALIGN(4);              /* Align to 4-byte boundary */
        *(.rodata)                 /* All .rodata sections */
        *(.rodata*)                /* All .rodata.* sections */
        . = ALIGN(4);              /* Align to 4-byte boundary */
    } >FLASH

    /**
     * .ARM: ARM-specific sections
     * 
     * Contains ARM-specific metadata:
     *   - Build attributes
     *   - Exception handling
     *   - Debug information
     */
    .ARM.extab :
    {
        *(.ARM.extab*)             /* Exception handling tables */
    } >FLASH

    .ARM :
    {
        __exidx_start = .;         /* Exception index start */
        *(.ARM.exidx*)             /* Exception index tables */
        __exidx_end = .;           /* Exception index end */
    } >FLASH

    /**
     * .preinit_array, .init_array, .fini_array
     * 
     * Constructor/Destructor arrays (C++):
     *   - .preinit_array: Called before main()
     *   - .init_array: Called before main() (constructors)
     *   - .fini_array: Called after main() (destructors)
     * 
     * These are used for C++ global object initialization.
     */
    .preinit_array :
    {
        PROVIDE_HIDDEN (__preinit_array_start = .);
        KEEP (*(.preinit_array*))
        PROVIDE_HIDDEN (__preinit_array_end = .);
    } >FLASH

    .init_array :
    {
        PROVIDE_HIDDEN (__init_array_start = .);
        KEEP (*(SORT(.init_array.*)))
        KEEP (*(.init_array*))
        PROVIDE_HIDDEN (__init_array_end = .);
    } >FLASH

    .fini_array :
    {
        PROVIDE_HIDDEN (__fini_array_start = .);
        KEEP (*(SORT(.fini_array.*)))
        KEEP (*(.fini_array*))
        PROVIDE_HIDDEN (__fini_array_end = .);
    } >FLASH

    /* ── FLASH End Markers ────────────────────────────────────────────── */

    /**
     * _sidata: FLASH end (used for .data initialization)
     * 
     * This symbol marks where .data init values end in FLASH.
     * The startup code uses this to copy .data from FLASH to SRAM.
     * 
     * Usage in startup code:
     *   ldr r2, =_sidata    /* Source address in FLASH */
     */
    _sidata = .;

    /* ── Initialized Data Section (SRAM) ──────────────────────────────── */

    /**
     * .data: Initialized Global/Static Variables
     * 
     * Contains variables with initial values:
     *   - int x = 5;
     *   - char str[] = "hello";
     *   - static float pi = 3.14;
     * 
     * Storage:
     *   - In FLASH: Initial values (stored, read-only)
     *   - In SRAM: Runtime values (copied at startup, read-write)
     * 
     * Layout:
     *   _sdata: Start address in SRAM
     *   _edata: End address in SRAM
     *   _sidata: Start address in FLASH (defined above)
     * 
     * Startup code copies from _sidata to _sdata until _edata.
     * 
     * Reference: startup_stm32h743.s, Reset_Handler
     */
    .data :
    {
        . = ALIGN(4);              /* Align to 4-byte boundary */
        _sdata = .;                /* Create global symbol _sdata */
        *(.data)                   /* All .data sections */
        *(.data*)                  /* All .data.* sections */
        . = ALIGN(4);              /* Align to 4-byte boundary */
        _edata = .;                /* Create global symbol _edata */
    } >SRAM1 AT> FLASH

    /* ── Uninitialized Data Section (SRAM) ────────────────────────────── */

    /**
     * .bss: Zero-Initialized Global/Static Variables
     * 
     * Contains variables without initial values (zero by default):
     *   - int y;           /* Implicitly 0 */
     *   - static char buf[1024];
     *   - float array[256];
     * 
     * Storage:
     *   - Only in SRAM (no FLASH storage needed)
     *   - Zeroed by startup code
     * 
     * Layout:
     *   _sbss: Start address in SRAM
     *   _ebss: End address in SRAM
     * 
     * Startup code zeros from _sbss to _ebss.
     * 
     * Reference: startup_stm32h743.s, Reset_Handler
     */
    .bss :
    {
        . = ALIGN(4);              /* Align to 4-byte boundary */
        _sbss = .;                 /* Create global symbol _sbss */
        __bss_start__ = _sbss;     /* Alternative name */
        *(.bss)                    /* All .bss sections */
        *(.bss*)                   /* All .bss.* sections */
        *(COMMON)                  /* Common symbols */
        . = ALIGN(4);              /* Align to 4-byte boundary */
        _ebss = .;                 /* Create global symbol _ebss */
        __bss_end__ = _ebss;       /* Alternative name */
    } >SRAM1

    /* ── Heap and Stack (SRAM1) ───────────────────────────────────────── */

    /**
     * .heap: Dynamic Memory Allocation
     * 
     * Used by malloc() / free() for dynamic allocation.
     * 
     * Layout:
     *   __heap_base: Start of heap (after .bss)
     *   __heap_limit: End of heap (before stack)
     * 
     * Size: Defined in startup_stm32h743.s (4 KB default)
     * 
     * Note: In embedded systems, we try to avoid dynamic allocation.
     * This is just a safety net for library functions that require it.
     */
    ._heap :
    {
        . = ALIGN(8);              /* Align to 8-byte boundary */
        __heap_base = .;
        . = . + Heap_Size;         /* Allocate heap space */
        __heap_limit = .;
    } >SRAM1

    /**
     * .stack: Main Stack
     * 
     * Used for:
     *   - Local variables
     *   - Function call frames
     *   - Interrupt contexts
     *   - Nested function calls
     * 
     * Layout:
     *   __stack_limit: Start of stack (after heap)
     *   __stack_top: End of stack (top of SRAM1)
     * 
     * Size: Defined in startup_stm32h743.s (8 KB default)
     * Stack grows DOWNWARD (from __stack_top to __stack_limit).
     */
    ._stack :
    {
        . = ALIGN(8);              /* Align to 8-byte boundary */
        __stack_limit = .;
        . = . + Stack_Size;        /* Allocate stack space */
        __stack_top = .;
    } >SRAM1

    /* ── Unused Sections (optional) ───────────────────────────────────── */

    /**
     * .ARM.attributes: ARM build attributes
     * 
     * Contains metadata about ARM architecture version, ABI, etc.
     * Not needed at runtime, but useful for debugging.
     */
    /DISCARD/ :
    {
        *(.ARM.attributes)         /* Discard ARM attributes */
        *(.comment)                /* Discard compiler comments */
        *(.note*)                  /* Discard ELF notes */
    }
}

/* ── End of Linker Script ──────────────────────────────────────────────────── */
